"""Alpaca PAPER broker behind our Broker interface (ROADMAP build order, paper only).

Rules (fail closed):
- Constructing refuses unless paper is exactly True and one pair of key names is set and
  non-empty: APCA_API_KEY_ID and APCA_API_SECRET_KEY first, else ALPACA_API_KEY and
  ALPACA_API_SECRET (engine.envkeys; one name from each pair is refused). Keys are read from the
  environment only and are never stored in attributes, logged or put in the ledger. No
  base-URL variable is read: the client is always built with paper=True.
- The alpaca-py package is imported lazily, only when no client is injected (tests
  inject a fake client and never need alpaca-py or the network).
- Every submit goes through engine.governor.check first; refusals, orders and fills
  are written to the ledger. Only us_equity and crypto MARKET orders are supported here.
- Fractional equity (ADR-0023 D12): qty may be fractional (we send up to 6 decimals; Alpaca
  allows 9). Alpaca accepts fractional orders only as time_in_force=day market orders in
  regular hours, so every us_equity order is sent as DAY; an order under $1 notional
  (qty * est_price) is refused here before it reaches Alpaca.
- Dollar buys (spec 04, complete; plan/bearings.md): request_fields() is the one place that decides what
  is sent. A us_equity buy with a fractional qty and an est_price goes as a NOTIONAL market
  order for qty * est_price rounded DOWN to whole cents (Alpaca rejects a notional with more
  than 2 decimals, and qty together with notional); every other order goes with qty, as
  before. A dollar amount under $1 is refused before the governor. The governor still sees
  qty and est_price. The ledger "order" record's payload says which with sent_as
  ("notional" or "qty") and, for a dollar order, notional_usd.
- Crypto (ADR-0010 paper only, ADR-0023 D10): symbol like BTC/USD, sent as a market order
  with time_in_force=gtc (Alpaca crypto accepts gtc or ioc, not day). Still governor-checked.
  Shorting is refused by the adapter itself (crypto cannot be sold short on any Alpaca
  account, docs/ACCOUNT-FACTS.md): a crypto sell must be <= the held qty. Alpaca reports
  crypto positions as "BTCUSD"; positions() maps them back to "BTC/USD" so the governor and
  the runner see the same symbol they order with.
- A client exception is recorded by its type plus what the broker answered (chunk 37.20, refusal detail):
  http_status, broker_code and request_id (the X-Request-Id header), each an int, an int or a short
  [A-Za-z0-9-] string, or null when the error carries no HTTP answer, and broker_message, the body's own
  "message" cut to 200 characters with every run of 16 or more letters and digits replaced by [cut].
  Never str(e), the raw body, the request, a URL or any other header, in case they echo credentials or
  the order. Each field is read by duck typing inside its own try, so the reader never raises.
  A request that cannot be built is a Rejection (nothing was sent). A send call that
  raises (S5-B, D27, chunk 24.9) is NOT a refusal: Alpaca may have taken the order. It writes a
  "submit outcome unknown" note under the client_order_id, returns Pending(None, UNKNOWN), and the
  order stays open to refresh_pending; see refresh_pending for "not received".
- An order Alpaca ends at once (status rejected, canceled or expired, nothing filled) is a
  Rejection with a "refusal" record (source alpaca, with order_id and status), not Pending (S5-H).
- positions() = held positions plus the rest of every order still open at the broker (S5-C,
  chunk 24.2; see open_order_positions), so a repeat run sizes to zero. Fails closed.
- Governor state: equity/cash/positions from the account; cumulative_loss =
  max(0, deposited_usd - equity), where deposited_usd is passed by the caller (the
  owner's total deposits, ADR-0005); today_loss = max(0, last_equity - equity);
  orders_today = ledger "order" records from this broker dated today (UTC), so a
  restart does not reset the count if the ledger persists.
- A market order is usually not filled at once, so submit may return Pending. Every
  order carries a client_order_id (uuid) that is sent to Alpaca and written to the
  ledger "order" record; refresh_pending() later looks the order up by it and
  appends the outcome (see below). Orders in a ledger written before this existed
  have no client_order_id and cannot be followed up.
- refresh_pending(max_age_minutes): for each ledger order with no final outcome,
  fetch its status and append a "fill" record for any NEW filled quantity (delta
  against what the ledger already holds for that order, price derived from the
  cumulative average) and, once the status is final, one "order_final" note.
  Idempotent: re-running writes nothing new. max_age_minutes decides which still-open orders
  are reported as stale in the result; it never cancels. An order whose send raised and that
  Alpaca does not know (lookup 404) once older than max_age_minutes is closed with an
  "order_final" note of status "not_received"; younger, or any other lookup error, it stays open.
- cancel_stale(max_age_minutes): cancels open orders older than the age. CANCELS BYPASS
  THE GOVERNOR AND THE STOP FLAG: a cancel can only reduce risk. The request and its
  result are ledger notes; the order's final/partial outcome is then refreshed.
- STOP flag (engine.stop): submit refuses new orders while the flag file exists
  (default config/STOP), and whenever the flag cannot be checked: unreadable, parent
  missing, or a stop_path that is empty or None all count as stopped. The kill switch is
  chosen: ADR-0022 (Accepted) chose disabling the workflow in GitHub, and CHARTER.md s4
  adds this flag beside it. The flag has three readers: this submit (every order),
  scripts/daily_paper_run.py (once per run) and scripts/alerts.py (to report it).
- Bracket orders, cancel by id and lists by id prefix (plan 35, chunk 35.4; for the day-trading track,
  whose orders carry a "dt-" client order id, kept apart from the daily track in the same account).
  submit_bracket(BracketOrder, prefix): one request, an entry as a day MARKET buy with a stop-loss leg and a
  take-profit leg held by Alpaca. us_equity, buy, whole shares only; stop < est_price < target, every price in
  whole cents (up to 4 decimals under $1); a request that cannot be built is a Rejection and nothing is sent.
  The caller supplies the client_order_id and it must start with the prefix. Same governor, stop flag, ledger and
  "submit outcome unknown" rules as submit(); the governor also gets stop_price, so the risk-per-trade limb
  applies (limits without risk_per_trade_pct refuse a bracket). Ledger "order" record: sent_as "bracket" with
  stop_price and target_price. refresh_pending learns the entry fill and each exit leg's fill (a "fill" record
  with side sell and leg "stop_loss" or "take_profit", client_order_id the parent's) once each, and closes the
  order with one "order_final" note only when the entry and both legs are final.
  cancel_by_id(order_id, prefix): cancels one open order, only when its client_order_id (a leg's parent's)
  starts with the prefix; any other order is refused and nothing is sent. Bypasses governor and stop flag. A cancel
  Alpaca refuses is followed by a read of the order's status: a final one (the other leg's cancel took it) is the
  result "already_closed" and ok, not "cancel failed"; one still open, or a status that cannot be read, stays a failure.
  open_orders_by_prefix and positions_by_prefix read the account's orders from `since` (default LOOKBACK_DAYS
  days back) in ONE request of at most ORDERS_PAGE_MAX orders, legs nested. When that window holds a sell whose buy
  lies before it (a net short), the position readers read again from further back (WIDER_DAYS) and fail closed only
  when the widest window is net short too; a given `since` is read once, as given. A full page raises AdapterError
  (fail closed: a partial list is never returned); so does a read error, a net short, or a filled order
  without a price. Positions are the prefix's own buys minus sells, never the account's position list (another
  track may hold the same symbol). Legs carry their own generated ids, so they are attributed to the prefix
  through their parent (nested, or by group_id when listed alone). sell_by_prefix sells whole shares of a
  prefix position, refusing more than the prefix's net position.
  AlpacaPaperBroker(broker_name=...) is the name written into every record and used to filter this adapter's own
  ledger records (default BROKER, so the daily track's records are unchanged); the day-trading track passes its
  config's "alpaca_paper_dt". submit_bracket(gov_state=...) judges a caller's account_state (the pot's) instead of
  the account's.
This module never runs against a live endpoint: paper=True is the only accepted value.
"""
import inspect
import math
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal
from pathlib import Path

from engine import envkeys
from engine.broker import Fill, Order, Pending, Rejection
from engine.governor import check, check_spread
from engine.stop import is_stopped

DEFAULT_STOP_PATH = Path(__file__).resolve().parent.parent / "config" / "STOP"
FINAL_STATUSES = ("filled", "canceled", "expired", "rejected", "replaced")
# A cancel finds the order "already closed" only in these: a replaced order has a live successor, so it is not one.
CLOSED_STATUSES = tuple(x for x in FINAL_STATUSES if x != "replaced")
BROKER = "alpaca_paper"
_EPS = 1e-9
MIN_FRACTIONAL_USD = 1.0
OPEN_ORDERS_PAGE = 50     # alpaca-py get_orders() returns at most 50 by default; a full page fails closed
_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{1,64}")
_LONG_RUN = re.compile(r"[A-Za-z0-9]{16,}")
_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
MESSAGE_MAX = 200


def _int_or_none(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, str) and v.strip().isascii() and v.strip().isdigit():
        return int(v.strip())
    return None


def _send_error_detail(e):
    """What the broker answered, from an exception a send raised (chunk 37.20). Never raises; each field is None
    when it is missing or malformed. Reads only the status, the numeric code, X-Request-Id and the body's
    message (scrubbed); never str(e), the raw body, the request, a URL or another header."""
    out = {"http_status": None, "broker_code": None, "request_id": None, "broker_message": None}
    try:
        st = _int_or_none(getattr(e, "status_code", None))
        if st is None:
            st = _int_or_none(getattr(getattr(e, "response", None), "status_code", None))
        out["http_status"] = st
    except Exception:
        pass
    try:
        out["broker_code"] = _int_or_none(getattr(e, "code", None))
    except Exception:
        pass
    try:
        h = getattr(getattr(e, "response", None), "headers", None)
        rid = h.get("X-Request-Id") if h is not None else None
        if isinstance(rid, str) and _REQUEST_ID.fullmatch(rid):
            out["request_id"] = rid
    except Exception:
        pass
    try:
        m = getattr(e, "message", None)
        if isinstance(m, str) and "{" not in m and "}" not in m:     # braces mean a pasted body: drop it all
            m = _CTRL.sub("", m)[:MESSAGE_MAX]
            out["broker_message"] = _LONG_RUN.sub("[cut]", m)
    except Exception:
        pass
    return out


send_error_detail = _send_error_detail     # the public name, for the scripts that report a raised send

UNKNOWN = "submit outcome unknown"   # note msg and Pending status for a send call that raised (D27)
ORDER_FOUND = "order found"          # note msg: a lookup found an outcome-unknown order still open, nothing filled
ALREADY_CLOSED = "already_closed"   # cancel_by_id: Alpaca refused the cancel because the order was already final
ENDED_AT_ONCE = ("rejected", "canceled", "expired")   # a final status that, with nothing filled, is a rejection
NOT_RECEIVED = "not_received"        # order_final status: a send that raised, and Alpaca has no such order
ORDERS_PAGE_MAX = 500     # alpaca-py GetOrdersRequest.limit maximum; a full page fails closed (chunk 35.4)
LOOKBACK_DAYS = 5         # how far back open_orders_by_prefix / positions_by_prefix read when since is not given
WIDER_DAYS = (10, 20, 40, 80)   # then, only when that window cuts a buy from its sell (NetShortError), in this order
MIN_PREFIX_LEN = 3        # a shorter prefix could match another track's ids ("dt-" is the shortest in use)
MAX_COID_LEN = 128        # Alpaca's client_order_id limit
SPREAD_OPEN = "spread_open"     # _refresh_spread status: the order may be final but its legs cannot be recorded yet
SPREAD_UNEVEN = "spread_legs_uneven"   # note msg: the two legs of a spread order filled different quantities
BRACKET_OPEN = "bracket_open"   # _refresh_bracket status: the entry may be final but the group is not


class AdapterError(Exception):
    pass


class NetShortError(AdapterError):
    """A prefix's fills net below zero: a sell (or a close) whose buy (or open) lies before the orders read."""


def _alpaca_request(order, client_order_id=None):
    """request_fields() as an alpaca-py MarketOrderRequest. Decides nothing itself."""
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import MarketOrderRequest
    f = request_fields(order, client_order_id)
    f["side"], f["time_in_force"] = OrderSide(f["side"]), TimeInForce(f["time_in_force"])
    return MarketOrderRequest(**f)


def time_in_force_for(order, enum):
    """DAY for us_equity (required for fractional qty and for notional), GTC for crypto.
    `enum` is TimeInForce."""
    return enum.GTC if order.asset_class == "crypto" else enum.DAY


class _Tif:
    DAY, GTC = "day", "gtc"


def _order_size(order):
    """What the order asked for, as the refusal's order_size records it (spec 42): the symbol, side, qty and
    est_price as sent to the governor, and notional_usd = qty x est_price (null without a price)."""
    px = order.est_price
    return {"symbol": order.symbol, "side": order.side, "qty": order.qty,
            "est_price": None if px is None else float(px),
            "notional_usd": None if px is None else float(order.qty) * float(px)}


def notional_usd(order):
    """Dollars to send for this order, or None when it goes as a quantity order.

    A dollar order is a us_equity buy with a fractional qty and an est_price. The dollars are
    qty * est_price rounded DOWN to whole cents, worked out in decimal from the numbers as
    written (0.29 * 100 is 29.00, not the float 28.999999999999996 floored to 28.99). The
    result can be under MIN_FRACTIONAL_USD; the callers refuse that.
    """
    if order.asset_class != "us_equity" or order.side != "buy" or order.est_price is None:
        return None
    qty, price = float(order.qty), float(order.est_price)
    if not math.isfinite(qty) or not math.isfinite(price):
        raise AdapterError("qty and est_price must be finite numbers")
    if qty.is_integer():
        return None
    cents = (Decimal(repr(qty)) * Decimal(repr(price))).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
    return float(cents)


def request_fields(order, client_order_id=None):
    """What is sent to Alpaca for this order, as a plain dict: symbol, side, time_in_force
    ("day" or "gtc"), client_order_id, and exactly one of qty or notional. Pure; needs no
    alpaca-py. Raises AdapterError (nothing may be sent) for a dollar amount under $1."""
    f = {"symbol": order.symbol, "side": order.side,
         "time_in_force": time_in_force_for(order, _Tif), "client_order_id": client_order_id}
    usd = notional_usd(order)
    if usd is None:
        f["qty"] = order.qty
    elif usd < MIN_FRACTIONAL_USD:
        raise AdapterError(f"fractional order under ${MIN_FRACTIONAL_USD:g} notional")
    else:
        f["notional"] = usd
    return f


_QUOTES = ("USDT", "USDC", "USD", "BTC")


def _norm_symbol(p):
    """Alpaca position symbol -> the symbol we order with (BTCUSD -> BTC/USD for crypto)."""
    sym = str(p.symbol)
    ac = str(getattr(getattr(p, "asset_class", ""), "value", getattr(p, "asset_class", ""))).lower()
    if "crypto" in ac and "/" not in sym:
        for q in _QUOTES:
            if sym.endswith(q) and len(sym) > len(q):
                return f"{sym[:-len(q)]}/{q}"
    return sym


def _status(x):
    s = str(getattr(x, "value", x)).lower()
    return s.rsplit(".", 1)[-1]


@dataclass
class FollowUp:
    updated: list = field(default_factory=list)      # client_order_ids that got new ledger records
    still_open: list = field(default_factory=list)
    stale: list = field(default_factory=list)        # open and older than max_age_minutes
    errors: list = field(default_factory=list)       # (client_order_id, exception type name)
    warnings: list = field(default_factory=list)     # (client_order_id, what): a spread order the ledger could not follow


@dataclass(frozen=True)
class BracketOrder:
    """A long whole-share entry with its stop and its target, sent as one Alpaca bracket (chunk 35.4)."""
    symbol: str
    qty: int
    est_price: float
    stop_price: float
    target_price: float
    client_order_id: str
    asset_class: str = "us_equity"
    side: str = "buy"


@dataclass(frozen=True)
class CancelResult:
    ok: bool
    order_id: object = None
    client_order_id: object = None     # the prefixed order's id (for a leg, its parent's)
    result: str = ""                   # "cancel accepted" | "already_closed" | "cancel failed: <type>" | "" when refused
    reasons: tuple = ()                # why it was refused (nothing was sent)


def bracket_request_fields(b, client_order_id=None):
    """What is sent for a bracket, as a plain dict. Pure; needs no alpaca-py."""
    return {"symbol": b.symbol, "side": "buy", "qty": int(b.qty), "time_in_force": "day",
            "client_order_id": client_order_id or b.client_order_id, "order_class": "bracket",
            "take_profit": {"limit_price": float(b.target_price)}, "stop_loss": {"stop_price": float(b.stop_price)}}


def _alpaca_bracket_request(b, client_order_id=None):
    """bracket_request_fields() as an alpaca-py MarketOrderRequest with order_class BRACKET."""
    from alpaca.trading.enums import OrderClass, OrderSide, TimeInForce
    from alpaca.trading.requests import MarketOrderRequest, StopLossRequest, TakeProfitRequest
    f = bracket_request_fields(b, client_order_id)
    return MarketOrderRequest(symbol=f["symbol"], qty=f["qty"], side=OrderSide(f["side"]),
                              time_in_force=TimeInForce(f["time_in_force"]), order_class=OrderClass.BRACKET,
                              take_profit=TakeProfitRequest(**f["take_profit"]),
                              stop_loss=StopLossRequest(**f["stop_loss"]), client_order_id=f["client_order_id"])


def _orders_filter(status="all", nested=True, limit=ORDERS_PAGE_MAX, after=None):
    """An alpaca-py GetOrdersRequest (legs rolled up under their parent when nested)."""
    from alpaca.trading.enums import QueryOrderStatus
    from alpaca.trading.requests import GetOrdersRequest
    return GetOrdersRequest(status=QueryOrderStatus(status), nested=nested, limit=limit, after=after)


def _nested_filter():
    """An alpaca-py GetOrderByIdRequest(nested=True), or None when alpaca-py is not importable."""
    try:
        from alpaca.trading.requests import GetOrderByIdRequest
        return GetOrderByIdRequest(nested=True)
    except ImportError:
        return None


def _good_number(x):
    return not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x) and x > 0


def _in_cents(x):
    """True when x is written in whole cents (up to 4 decimals under $1, Alpaca's sub-dollar tick)."""
    places = 2 if x >= 1 else 4
    d = Decimal(repr(float(x)))
    return d == d.quantize(Decimal(1).scaleb(-places))


def _whole_qty(q):
    return not isinstance(q, bool) and isinstance(q, (int, float)) and math.isfinite(q) and q >= 1 and float(q).is_integer()


def _prefix_reason(prefix):
    if not isinstance(prefix, str) or len(prefix) < MIN_PREFIX_LEN or prefix != prefix.strip():
        return f"prefix must be a string of at least {MIN_PREFIX_LEN} characters with no outer spaces"
    return None


def _coid_reason(coid, prefix):
    if not isinstance(coid, str) or not coid.startswith(prefix):
        return "client_order_id must be a string that starts with the prefix"
    if len(coid) > MAX_COID_LEN:
        return f"client_order_id must be at most {MAX_COID_LEN} characters"
    return None


def _json_safe(v):
    if v is None or isinstance(v, str):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
        return v
    return repr(v)


WHY_KEYS = ("kind", "rule", "at", "stop_price", "parent_client_order_id", "source")


def _why_field(why):
    """The `why` an exit's order record carries (spec 42, A6): the six keys of the spec, each made safe for the
    ledger, or None when the caller gave none (or not a dict): the record is then the one written before. A
    reason never decides whether an order goes, so a bad one is dropped, not refused."""
    if not isinstance(why, dict):
        return None
    return {k: _json_safe(why.get(k)) for k in WHY_KEYS}


def _safe_order(symbol, side, qty, est_price, asset_class="us_equity"):
    """An Order for a refusal record whatever the caller passed: nothing the ledger cannot write."""
    return Order(symbol=_json_safe(symbol), side=_json_safe(side), qty=_json_safe(qty),
                 est_price=_json_safe(est_price), asset_class=_json_safe(asset_class))


# -- crypto (spec 37, chunk 37.5): market buy, resting stop-limit sell, market sell, cancel, fractional positions --
CRYPTO_QTY_PLACES = 9            # Alpaca allows up to 9 decimals of a coin
CANCEL_TRIES = 5                 # confirm_cancel: how many times the order is re-read
CANCEL_WAIT_S = 1.0              # confirm_cancel: seconds between reads
_CRYPTO_SYM = re.compile(r"^[A-Z0-9]{2,10}/(?:%s)$" % "|".join(_QUOTES))


@dataclass(frozen=True)
class CancelConfirm:
    confirmed: bool                  # True once the order read back canceled (or any other final status)
    status: str = ""                 # the last status read ("" when it could not be read)
    tries: int = 0                   # reads made
    filled_qty: str = "0"            # the order's filled quantity at the last read, as a string


def _dec(x, what, positive=True):
    """x (Decimal, str or int; never a float or bool) as a finite Decimal, or a reason string."""
    if isinstance(x, bool) or isinstance(x, float) or not isinstance(x, (Decimal, str, int)):
        return None, f"{what} must be a Decimal, a string or an int (not a float)"
    try:
        d = Decimal(x.strip() if isinstance(x, str) else x)
    except Exception:
        return None, f"{what} must be a number"
    if not d.is_finite():
        return None, f"{what} must be finite"
    if positive and d <= 0:
        return None, f"{what} must be above zero"
    return d, None


def _plain(d):
    """A Decimal as a plain string with no exponent and no trailing zeros ("0.5", "100")."""
    t = format(d, "f")
    return t.rstrip("0").rstrip(".") if "." in t else t


def _crypto_qty(qty):
    d, why = _dec(qty, "qty")
    if why:
        return None, why
    if d != d.quantize(Decimal(1).scaleb(-CRYPTO_QTY_PLACES)):
        return None, f"qty has more than {CRYPTO_QTY_PLACES} decimals"
    return d, None


def crypto_request_fields(symbol, side, qty, client_order_id, stop_price=None, limit_price=None):
    """What is sent for a crypto order, as a plain dict of strings (qty and prices are strings). Pure; needs no
    alpaca-py. type is "market", with both prices "stop_limit", with only a limit_price "limit" (the probe, chunk
    37.23); time_in_force is always "gtc"."""
    f = {"symbol": symbol, "side": side, "qty": _plain(qty), "type": "market", "time_in_force": "gtc",
         "client_order_id": client_order_id}
    if stop_price is not None:
        f.update(type="stop_limit", stop_price=_plain(stop_price), limit_price=_plain(limit_price))
    elif limit_price is not None:
        f.update(type="limit", limit_price=_plain(limit_price))
    return f


def _alpaca_crypto_request(f):
    """crypto_request_fields() as an alpaca-py MarketOrderRequest, StopLimitOrderRequest or LimitOrderRequest."""
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import LimitOrderRequest, MarketOrderRequest, StopLimitOrderRequest
    g = {k: v for k, v in f.items() if k != "type"}
    g["side"], g["time_in_force"] = OrderSide(g["side"]), TimeInForce(g["time_in_force"])
    return {"stop_limit": StopLimitOrderRequest, "limit": LimitOrderRequest}.get(f["type"], MarketOrderRequest)(**g)


# -- two-leg option spreads (plan 43, chunk 43.7): one multi-leg limit order, day, ratio 1:1 -----------------
# A spread is one unit (engine.governor.spread_key). The adapter knows nothing of the pot that sends it: the
# prefix and the broker name arrive as arguments and constructor values, and the pot's account_state arrives as
# gov_state, as for submit_bracket. Prices are dollars a share and never negative in our records.
MLEG = "mleg"


def _mleg_limit_price(intent, net_side, net_price):
    """The limit_price Alpaca takes for a multi-leg order: positive when the order PAYS (an open of a debit
    unit, a close of a credit unit), negative when it RECEIVES (an open of a credit unit, a close of a debit
    unit). net_price is the non-negative net price a share. UNCONFIRMED for a negative price: Alpaca's docs
    show only positive debit examples and treat a credit as a negative net price in the cost basis text; the
    sign for a credit order is confirmed only by the first paper credit spread (plan chunk 43.16). This is the
    one place the rule lives."""
    pays = (intent == "open") == (net_side == "debit")
    return round(float(net_price) if pays else -float(net_price), 2)


@dataclass(frozen=True)
class SpreadOrder:
    """One two-leg spread order, open or close, as one unit (plan 43, Record shapes). The bought leg is the
    unit's long leg and the sold leg its short leg, whatever the intent: a close reverses both."""
    unit: str
    underlying: str
    expiry: str
    right: str                 # "call" | "put"
    long_symbol: str
    short_symbol: str
    long_strike: float
    short_strike: float
    qty: int
    net_side: str              # "debit" | "credit": the unit's kind, on open and close alike
    limit_net: float           # the net price a share, never negative
    intent: str                # "open" | "close"
    coid: str
    max_loss_usd: float
    target_net: object = None  # an open only
    stop_net: object = None
    exit_by: object = None

    def to_governor(self):
        """The order dict engine.governor.check_spread reads."""
        return {"kind": "spread", "intent": self.intent, "underlying": self.underlying, "expiry": self.expiry,
                "right": self.right, "long_symbol": self.long_symbol, "short_symbol": self.short_symbol,
                "long_strike": self.long_strike, "short_strike": self.short_strike, "net_side": self.net_side,
                "order_type": "limit", "qty": self.qty, "net_price": self.limit_net}

    def to_payload(self, broker):
        """The ledger "order" record's payload (exactly the Record shapes of plan 43, plus broker)."""
        p = {"client_order_id": self.coid, "intent": self.intent, "unit": self.unit, "underlying": self.underlying,
             "expiry": self.expiry, "right": self.right, "long_symbol": self.long_symbol,
             "short_symbol": self.short_symbol, "long_strike": self.long_strike, "short_strike": self.short_strike,
             "qty": self.qty, "net_side": self.net_side, "limit_net": self.limit_net,
             "max_loss_usd": self.max_loss_usd, "order_class": MLEG, "broker": broker}
        if self.intent == "open":
            p.update(target_net=self.target_net, stop_net=self.stop_net, exit_by=self.exit_by)
        return p


def spread_request_fields(o):
    """What is sent for a spread order, as a plain dict. Pure; needs no alpaca-py. Open: the bought leg is
    buy / buy_to_open and the sold leg sell / sell_to_open; close: the bought leg is sold (sell_to_close) and
    the sold leg bought back (buy_to_close). Legs are ratio 1, qty whole contracts, limit, day."""
    if o.intent == "open":
        long_leg, short_leg = ("buy", "buy_to_open"), ("sell", "sell_to_open")
    else:
        long_leg, short_leg = ("sell", "sell_to_close"), ("buy", "buy_to_close")
    return {"qty": int(o.qty), "order_class": MLEG, "type": "limit", "time_in_force": "day",
            "limit_price": _mleg_limit_price(o.intent, o.net_side, o.limit_net), "client_order_id": o.coid,
            "legs": [{"symbol": o.long_symbol, "ratio_qty": "1", "side": long_leg[0], "position_intent": long_leg[1]},
                     {"symbol": o.short_symbol, "ratio_qty": "1", "side": short_leg[0],
                      "position_intent": short_leg[1]}]}


def _alpaca_spread_request(f):
    """spread_request_fields() as an alpaca-py LimitOrderRequest with order_class MLEG."""
    from alpaca.trading.enums import OrderClass, OrderSide, PositionIntent, TimeInForce
    from alpaca.trading.requests import LimitOrderRequest, OptionLegRequest
    legs = [OptionLegRequest(symbol=g["symbol"], ratio_qty=float(g["ratio_qty"]), side=OrderSide(g["side"]),
                             position_intent=PositionIntent(g["position_intent"])) for g in f["legs"]]
    return LimitOrderRequest(qty=f["qty"], order_class=OrderClass.MLEG, time_in_force=TimeInForce(f["time_in_force"]),
                             limit_price=f["limit_price"], client_order_id=f["client_order_id"], legs=legs)


def _cents(x):
    return round(float(x), 2) == float(x)



class AlpacaPaperBroker:
    def __init__(self, ledger, limits, deposited_usd, paper=True, client=None,
                 env=None, request_builder=None, stop_path=DEFAULT_STOP_PATH, safety=None, broker_name=BROKER):
        if paper is not True:
            raise AdapterError("paper must be True: this adapter is paper only")
        if not isinstance(broker_name, str) or not broker_name.strip() or broker_name != broker_name.strip():
            raise AdapterError("broker_name must be a non-empty string with no outer spaces")
        self._spread_warnings = []  # (client_order_id, what) a spread follow-up could not record (chunk 43.7)
        self._send_details = {}     # client_order_id -> _send_error_detail, for a send that raised (chunk 37.20)
        env = os.environ if env is None else env
        key, secret = envkeys.resolve(env)
        if not key or not secret:
            raise AdapterError(envkeys.MISSING)
        if isinstance(deposited_usd, bool) or not isinstance(deposited_usd, (int, float)) or deposited_usd <= 0:
            raise AdapterError("deposited_usd must be a positive number")
        if limits.get("mode") != "paper":
            raise AdapterError("limits mode must be paper")
        if client is None:
            from alpaca.trading.client import TradingClient  # lazy: not needed in tests
            client = TradingClient(key, secret, paper=True)
        self._paper_only = True    # set only after the paper-is-True check above (guards every crypto send)
        self._client = client
        self._ledger, self._limits = ledger, limits
        self._deposited = float(deposited_usd)
        self._build = request_builder or _alpaca_request
        try:
            self._build_takes_coid = len(inspect.signature(self._build).parameters) >= 2
        except (TypeError, ValueError):
            self._build_takes_coid = False
        self._stop_path = stop_path
        self._safety = safety     # engine.safety.Safety or None: latches and drawdown limits (ADR-0038)
        self._broker = broker_name   # written into every record and used to filter this adapter's own ledger

    # -- state --------------------------------------------------------------
    def held_positions(self):
        """What the account holds now, without orders still open."""
        return {_norm_symbol(p): float(p.qty) for p in self._client.get_all_positions()}

    def open_order_positions(self, prices=None, held=None):
        """Signed quantity still to fill on every order open at the broker, by symbol (S5-C, D23):
        a buy adds, a sell takes away, netted. Counts an order whether or not the ledger knows it. See
        _open_order_sides for the pricing and the fail-closed cases."""
        buys, sells = self._open_order_sides(self._list_open_orders(), prices, held)
        out = dict(buys)
        for sym, q in sells.items():
            out[sym] = out.get(sym, 0.0) - q
        return out

    def open_sell_positions(self, prices=None, held=None):
        """The rest of every sell order open at the broker, by symbol, as positive share counts."""
        return self._open_order_sides(self._list_open_orders(), prices, held)[1]

    def _list_open_orders(self):
        try:
            orders = list(self._client.get_orders())      # alpaca-py: status defaults to open
        except Exception as e:
            raise AdapterError(f"open orders could not be listed: {type(e).__name__}")
        if len(orders) >= OPEN_ORDERS_PAGE:
            raise AdapterError(f"{len(orders)} open orders: a full page, more may be open; not counted")
        return orders

    def _open_order_sides(self, orders, prices=None, held=None):
        """(buys, sells): the rest of every open order, by symbol, as positive share counts, kept apart
        so that a sell check can ignore open buys and a buy check can ignore open sells. The part
        already filled is in the held position, so only the rest is counted. A dollar order's rest is
        turned into shares with, in order: `prices[symbol]`, the held position's current price, the
        est_price of the ledger order with the same client_order_id. Fails closed (AdapterError) when
        a dollar order has no price or an order has neither qty nor notional."""
        prices = dict(prices or {})
        buys, sells = {}, {}
        for o in orders:
            if _status(o.status) in FINAL_STATUSES:
                continue
            sym = _norm_symbol(o)
            filled = float(o.filled_qty or 0)
            if o.qty is not None:
                rest = float(o.qty) - filled
            elif o.notional is not None:
                done = filled * float(o.filled_avg_price or 0)
                price = prices.get(sym) or self._position_price(sym, held) \
                    or self._ledger_est_price(getattr(o, "client_order_id", None))
                if not price:
                    raise AdapterError(f"open dollar order for {sym} has no price to count it in shares")
                rest = (float(o.notional) - done) / float(price)
            else:
                raise AdapterError(f"open order for {sym} has neither qty nor notional; not counted")
            side = sells if _status(o.side) == "sell" else buys
            side[sym] = side.get(sym, 0.0) + max(0.0, rest)
        return buys, sells

    def _position_price(self, sym, held=None):
        for p in (held if held is not None else self._client.get_all_positions()):
            if _norm_symbol(p) == sym and getattr(p, "current_price", None) is not None:
                return float(p.current_price)
        return None

    def _ledger_est_price(self, coid):
        if not coid:
            return None
        for r in self._ledger:
            if r["kind"] == "order" and r["payload"].get("client_order_id") == coid:
                return r["payload"].get("order", {}).get("est_price")
        return None

    def positions(self, prices=None, side=None):
        """Held positions plus orders still open at the broker, so a run that sizes from this does not
        order again what is already on its way (S5-C). side=None nets open buys and open sells (for
        sizing). side="sell" is held minus open sells, ignoring open buys, for the no-short checks;
        side="buy" is held plus open buys, ignoring open sells, for the position cap: never looser than
        held. Positions are read, then open orders listed, then positions read again; if the two position
        reads differ an order filled in between and could be counted twice (a netted figure would then
        be wrong in the unsafe direction), so this fails closed with AdapterError and the run sends
        nothing; a later run retries."""
        before = {_norm_symbol(p): float(p.qty) for p in self._client.get_all_positions()}
        orders = self._list_open_orders()
        raw = list(self._client.get_all_positions())
        pos = {_norm_symbol(p): float(p.qty) for p in raw}
        if pos != before:
            raise AdapterError("positions changed while open orders were being listed (an order filled); "
                               "not sizing from a mixed view")
        buys, sells = self._open_order_sides(orders, prices, raw)
        if side != "sell":
            for sym, q in buys.items():
                pos[sym] = pos.get(sym, 0.0) + q
        if side != "buy":
            for sym, q in sells.items():
                pos[sym] = pos.get(sym, 0.0) - q
        # Netting adds floats (1.1 - 1.0 = 0.10000000000000009); round to Alpaca's finest quantity (9
        # decimals) so the run, its sell cap and the governor all compare the same number.
        return {sym: round(q, 9) for sym, q in pos.items()}

    def crypto_qty_available(self):
        """{"BTC/USD": Decimal} the account's crypto positions can still sell (qty_available, else qty), exactly as
        Alpaca writes them (no float). Stock positions are ignored. Read only: it sends nothing and writes no ledger
        record. AdapterError (the exception type only) when the position list cannot be read."""
        try:
            raw = list(self._client.get_all_positions())
        except Exception as e:
            raise AdapterError(f"positions could not be listed: {type(e).__name__}")
        out = {}
        for p in raw:
            sym = _norm_symbol(p)
            if "/" not in sym:
                continue
            q = None
            for name in ("qty_available", "qty"):
                v = getattr(p, name, None)
                if v is None:
                    continue
                try:
                    q = Decimal(str(v))
                except Exception:
                    continue
                if q.is_finite():
                    break
                q = None
            if q is None:
                raise AdapterError(f"position quantity for {sym} unreadable")
            out[sym] = max(q, Decimal(0))
        return out

    def cash(self):
        return float(self._client.get_account().cash)

    def equity(self):
        return float(self._client.get_account().equity)

    def _orders_today(self):
        today = datetime.now(timezone.utc).date().isoformat()
        return sum(1 for r in self._ledger if r["kind"] == "order"
                   and r["payload"].get("broker") == self._broker and r["ts_utc"][:10] == today)

    def _gov_state(self, prices=None, side=None):
        st = self._account_state()
        st["positions"] = self.positions(prices, side)
        return st

    def _account_state(self):
        """Governor state without positions (the de-risk check needs no position)."""
        acct = self._client.get_account()
        eq = float(acct.equity)
        loss = max(0.0, self._deposited - eq)
        st = {"equity": eq, "cash": float(acct.cash),
              "cumulative_loss_usd": loss,
              "today_loss_usd": max(0.0, float(acct.last_equity) - eq),
              "orders_today": self._orders_today()}
        if self._safety is not None:
            st.update(self._safety.observe(eq, loss))
        return st

    def derisk_active(self, write=True):
        """True while ADR-0038's de-risk is on (15% below the equity peak, until back within 10%). False when
        this broker has no safety. With write=True (a submit run) it reads the account and may write ledger
        notes and a latch, like a submit does. With write=False (a dry run, D62) it gives the same answer
        and writes nothing."""
        if write:
            return bool(self._account_state().get("derisk"))
        if self._safety is None:
            return False
        return bool(self._safety.peek_derisk(float(self._client.get_account().equity)))

    # -- orders -------------------------------------------------------------
    def _refuse(self, source, reasons, order, coid=None, probe=False, facts=None):
        p = {"source": source, "reasons": list(reasons), "order": order.to_payload(), "broker": self._broker}
        if coid:
            p["client_order_id"] = coid
        if probe:
            p["probe"] = True
        if facts is not None:           # spec 42: only the governor's decision brings facts and the order's size
            p["facts"] = [dict(f) for f in facts]
            p["order_size"] = _order_size(order)
        self._ledger.append("refusal", p)
        return Rejection(source, tuple(reasons))

    def submit(self, order, client_order_id=None, why=None):
        if client_order_id is not None and not (isinstance(client_order_id, str)
                                                and 0 < len(client_order_id) <= MAX_COID_LEN):
            return self._refuse("broker", ["client_order_id must be a string of 1 to 128 characters"], order)
        if is_stopped(self._stop_path):   # fail closed; cancels are not affected
            return self._refuse("stop", ["stop flag is set (or unreadable): no new orders"], order)
        try:
            if order.asset_class not in ("us_equity", "crypto") or order.order_type != "market":
                return self._refuse("broker", ["adapter supports us_equity and crypto market orders only"], order)
            if (order.est_price is not None and order.qty != int(order.qty)
                    and order.qty * order.est_price < MIN_FRACTIONAL_USD):
                return self._refuse("broker", [f"fractional order under ${MIN_FRACTIONAL_USD:g} notional"], order)
            usd = notional_usd(order)     # None: a quantity order. The float product above can
            if usd is not None and usd < MIN_FRACTIONAL_USD:     # be 1.0 when the cents are 0.99.
                return self._refuse("broker", [f"fractional order under ${MIN_FRACTIONAL_USD:g} notional"], order)
            px = {order.symbol: order.est_price} if order.est_price else None
            if order.asset_class == "crypto" and order.side == "sell" \
                    and order.qty > self.positions(px, order.side).get(order.symbol, 0.0) + _EPS:
                return self._refuse("broker", ["crypto cannot be sold short: qty exceeds held"], order)
            decision = check(order.to_governor(), self._gov_state(px, order.side), self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}"], order)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order, facts=decision.facts)
        coid = str(uuid.uuid4()) if client_order_id is None else client_order_id
        sent = {"sent_as": "qty"} if usd is None else {"sent_as": "notional", "notional_usd": usd}
        if (why_field := _why_field(why)) is not None:     # spec 42 (A6): the exit reason, on the order record
            sent["why"] = why_field
        self._ledger.append("order", {"order": order.to_payload(), "broker": self._broker,
                                      "client_order_id": coid, **sent})
        try:   # building the request sends nothing: a failure here is a plain refusal
            req = self._build(order, coid) if self._build_takes_coid else self._build(order)
        except Exception as e:
            return self._refuse("alpaca", [f"request could not be built: {type(e).__name__}"], order, coid)
        try:
            res = self._client.submit_order(order_data=req)
        except Exception as e:
            # S5-B, D27: Alpaca may have taken the order before the call raised (a read timeout, say).
            # Never a refusal: the order stays open to refresh_pending, which looks it up by client order id.
            self._ledger.append("note", {"msg": UNKNOWN, "error": type(e).__name__,
                                         **self._remember_send_error(coid, e),
                                         "client_order_id": coid, "broker": self._broker})
            return Pending(None, UNKNOWN)
        oid, status = str(res.id), str(getattr(res.status, "value", res.status))
        filled = float(res.filled_qty or 0)
        if filled <= 0 and _status(status) in ENDED_AT_ONCE:
            # S5-H: Alpaca ended the order at once (rejected, canceled, expired) with nothing filled.
            # It is a rejection, not pending; the refusal record closes it for refresh_pending.
            # A zero-fill "filled" or "replaced" answer is not one: it falls through to Pending and
            # refresh_pending looks it up again.
            p = {"source": "alpaca", "reasons": [f"order {_status(status)} at once by alpaca"],
                 "order": order.to_payload(), "broker": self._broker, "client_order_id": coid,
                 "order_id": oid, "status": _status(status)}
            self._ledger.append("refusal", p)
            return Rejection("alpaca", tuple(p["reasons"]))
        if filled > 0 and res.filled_avg_price is not None:
            price = float(res.filled_avg_price)
            self._ledger.append("fill", {"symbol": order.symbol, "side": order.side, "qty": filled,
                                         "price": price, "order_id": oid, "client_order_id": coid,
                                         "status": _status(status), "broker": self._broker})
            return Fill(order.symbol, order.side, filled, price, 0.0,
                        datetime.now(timezone.utc).date(), 0.0, oid)
        self._ledger.append("note", {"msg": "order submitted, not yet filled", "order_id": oid,
                                     "status": status, "client_order_id": coid, "broker": self._broker})
        return Pending(oid, status)

    # -- follow-up ----------------------------------------------------------
    def _tracked(self):
        """Scan the ledger: client_order_id -> what we know about that order."""
        t = {}
        for r in self._ledger:
            p = r["payload"]
            coid = p.get("client_order_id")
            if p.get("broker") != self._broker or not coid:
                continue
            k = r["kind"]
            if k == "order":
                mleg = p.get("order_class") == "mleg"
                t[coid] = {"ts": r["ts_utc"], "order": p if mleg else p["order"], "order_id": None, "qty": 0.0,
                           "notional": 0.0, "final": False, "refused": False, "unknown": False,
                           "bracket": p.get("sent_as") == "bracket", "legs": {}, "probe": p.get("probe") is True,
                           "mleg": mleg, "long_notional": 0.0, "short_notional": 0.0, "uneven": None}
            elif coid in t:
                e = t[coid]
                if k == "refusal":
                    e["refused"] = True
                elif k == "fill" and e["mleg"]:      # a spread fill: contracts and each leg's price (chunk 43.7)
                    e["qty"] += float(p["qty"])
                    e["long_notional"] += float(p["qty"]) * float(p["long_price"])
                    e["short_notional"] += float(p["qty"]) * float(p["short_price"])
                elif k == "note" and p.get("msg") == SPREAD_UNEVEN:
                    e["uneven"] = (p.get("long_filled_qty"), p.get("short_filled_qty"))
                elif k == "fill":
                    if p.get("leg"):      # an exit leg of a bracket: kept apart from the entry's quantity
                        lg = e["legs"].setdefault(p["leg"], {"qty": 0.0, "notional": 0.0})
                        lg["qty"] += float(p["qty"])
                        lg["notional"] += float(p["qty"]) * float(p["price"])
                        continue
                    e["qty"] += float(p["qty"])
                    e["notional"] += float(p["qty"]) * float(p["price"])
                    e["order_id"] = e["order_id"] or p.get("order_id")
                    if p.get("status") == "filled" and not e["bracket"]:
                        e["final"] = True
                elif k == "note":
                    e["order_id"] = e["order_id"] or p.get("order_id")
                    if p.get("msg") == "order_final":
                        e["final"] = True
                    elif p.get("msg") == UNKNOWN:
                        e["unknown"] = True
        return t

    def _remember_send_error(self, coid, e):
        """The detail of a send that raised, kept for send_detail() and returned for the ledger note."""
        d = _send_error_detail(e)
        self._send_details[coid] = d
        return d

    def send_detail(self, client_order_id):
        """The broker's answer to a send that raised in this process, or None (chunk 37.20)."""
        return self._send_details.get(client_order_id)

    @staticmethod
    def _age_min(ts, now):
        return (now - datetime.fromisoformat(ts)).total_seconds() / 60.0

    def _open_orders(self):
        return {c: e for c, e in self._tracked().items() if not e["final"] and not e["refused"]}

    def _refresh_one(self, coid, e):
        """Fetch one order and append whatever is new. Returns (wrote_any, status)."""
        if e.get("bracket"):
            return self._refresh_bracket(coid, e)
        if e.get("mleg"):
            return self._refresh_spread(coid, e)
        res = self._client.get_order_by_client_id(coid)
        status = _status(res.status)
        oid = str(res.id)
        cum = float(res.filled_qty or 0)
        wrote = False
        if cum > e["qty"] + _EPS and res.filled_avg_price is not None:
            dq = cum - e["qty"]
            price = (cum * float(res.filled_avg_price) - e["notional"]) / dq
            self._ledger.append("fill", {
                "symbol": e["order"]["symbol"], "side": e["order"]["side"], "qty": dq, "price": price,
                "order_id": oid, "client_order_id": coid, "status": status,
                "cumulative_qty": cum, "cumulative_avg_price": float(res.filled_avg_price),
                "broker": self._broker, **({"probe": True} if e.get("probe") else {})})
            wrote = True
        if status in FINAL_STATUSES:
            self._ledger.append("note", {
                "msg": "order_final", "status": status, "order_id": oid, "client_order_id": coid,
                "filled_qty": cum, "avg_price": None if res.filled_avg_price is None
                else float(res.filled_avg_price), "broker": self._broker})
            wrote = True
        if not wrote and e.get("unknown") and not e["order_id"]:
            # An outcome-unknown send that Alpaca now answers for, still open, nothing filled. Note its id so
            # a later 404 cannot read it as never received (_tracked takes order_id from any note).
            self._ledger.append("note", {"msg": ORDER_FOUND, "order_id": oid, "status": status,
                                         "client_order_id": coid, "broker": self._broker})
        return wrote, status

    def refresh_pending(self, max_age_minutes, now=None):
        """Follow up every order with no final outcome. See the module docstring."""
        now = now or datetime.now(timezone.utc)
        out = FollowUp()
        self._spread_warnings = []
        for coid, e in self._open_orders().items():
            try:
                wrote, status = self._refresh_one(coid, e)
            except Exception as ex:   # lookup failed: name the type only
                if self._not_received(e, ex, now, max_age_minutes):
                    self._ledger.append("note", {
                        "msg": "order_final", "status": NOT_RECEIVED, "order_id": None,
                        "client_order_id": coid, "filled_qty": 0.0, "avg_price": None, "broker": self._broker})
                    out.updated.append(coid)
                else:
                    out.errors.append((coid, type(ex).__name__))
                continue
            if wrote:
                out.updated.append(coid)
            if status not in FINAL_STATUSES:
                out.still_open.append(coid)
                if self._age_min(e["ts"], now) > max_age_minutes:
                    out.stale.append(coid)
        out.warnings.extend(self._spread_warnings)
        self._spread_warnings = []
        return out

    def _not_received(self, e, ex, now, max_age_minutes):
        """True only when all hold (D27, fail closed): the send call raised (an UNKNOWN note), Alpaca
        never answered with an order id, the lookup said not found (HTTP 404, alpaca-py's
        APIError.status_code), and the order is older than max_age_minutes, so a slow broker is not
        read as an absent one. Any other failure leaves the order open and is reported."""
        if not e.get("unknown") or e["order_id"]:
            return False
        try:
            code = getattr(ex, "status_code", None)
        except Exception:
            return False
        return code == 404 and self._age_min(e["ts"], now) > max_age_minutes

    # -- bracket, cancel by id, lists by id prefix (chunk 35.4) -----------------------------------------
    _bracket_builder = None     # tests inject a builder; None means _alpaca_bracket_request
    _filter_builder = None      # tests inject a builder; None means _orders_filter
    _nested_builder = None      # tests inject a builder; None means _nested_filter

    def _bracket_reasons(self, b, prefix):
        """Why this bracket cannot be built (empty list: it can). Nothing is rounded: a price not in whole
        cents is a reason."""
        r = []
        why = _prefix_reason(prefix)
        if why:
            r.append(why)
        elif (why := _coid_reason(b.client_order_id, prefix)):
            r.append(why)
        if not isinstance(b.symbol, str) or not b.symbol.strip():
            r.append("symbol must be a non-empty string")
        if b.asset_class != "us_equity":
            r.append("a bracket is us_equity only")
        if b.side != "buy":
            r.append("a bracket is a buy only (long only)")
        if not _whole_qty(b.qty):
            r.append("qty must be a whole number of shares, 1 or more")
        ok = True
        for name in ("est_price", "stop_price", "target_price"):
            v = getattr(b, name)
            if not _good_number(v):
                r.append(f"{name} must be a positive finite number (a price)")
                ok = False
            elif not _in_cents(v):
                r.append(f"{name} must be in whole cents (a price of $1 or more has at most 2 decimals)")
                ok = False
        if ok and not b.stop_price < b.est_price:
            r.append("stop must be below est_price")
        if ok and not b.est_price < b.target_price:
            r.append("target must be above est_price")
        return r

    def submit_bracket(self, b, prefix, gov_state=None):
        """Send one whole-share bracket (a day market buy, its stop-loss leg and its take-profit leg) and
        write it to the ledger. Returns Pending (the usual case, also an outcome-unknown send), Fill (the
        entry filled at once) or Rejection (nothing sent; a "refusal" record). See the module docstring.
        gov_state: the account_state dict the governor should judge instead of the account's (the day-trading
        pot's own, engine.daytrade.pot.PotState.governor_state()); None reads the account as before. A copy is
        judged, and the account is not read at all."""
        pre = _safe_order(b.symbol, b.side, b.qty, b.est_price, b.asset_class)
        coid = b.client_order_id if isinstance(b.client_order_id, str) else None
        if is_stopped(self._stop_path):   # fail closed; cancels are not affected
            return self._refuse("stop", ["stop flag is set (or unreadable): no new orders"], pre, coid)
        reasons = self._bracket_reasons(b, prefix)
        if reasons:
            return self._refuse("broker", reasons, pre, coid)
        order = Order(b.symbol, "buy", int(b.qty), float(b.est_price))
        try:
            if "risk_per_trade_pct" not in self._limits:    # the risk limb must apply: no limit, no bracket
                return self._refuse("broker", ["limits have no risk_per_trade_pct: a bracket needs it"], order, coid)
            gov = order.to_governor()
            gov["stop_price"] = float(b.stop_price)
            state = (self._gov_state({order.symbol: order.est_price}, "buy") if gov_state is None
                     else dict(gov_state))
            decision = check(gov, state, self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}"], order, coid)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order, coid, facts=decision.facts)
        self._ledger.append("order", {"order": order.to_payload(), "broker": self._broker, "client_order_id": coid,
                                      "sent_as": "bracket", "stop_price": float(b.stop_price),
                                      "target_price": float(b.target_price)})
        try:   # building the request sends nothing: a failure here is a plain refusal
            req = (self._bracket_builder or _alpaca_bracket_request)(b, coid)
        except Exception as e:
            return self._refuse("alpaca", [f"request could not be built: {type(e).__name__}"], order, coid)
        try:
            res = self._client.submit_order(order_data=req)
        except Exception as e:
            # Same rule as submit() (D27): Alpaca may have taken it. Never a refusal; refresh_pending looks it up.
            self._ledger.append("note", {"msg": UNKNOWN, "error": type(e).__name__,
                                         **self._remember_send_error(coid, e),
                                         "client_order_id": coid, "broker": self._broker})
            return Pending(None, UNKNOWN)
        oid, status = str(res.id), str(getattr(res.status, "value", res.status))
        filled = float(res.filled_qty or 0)
        if filled <= 0 and _status(status) in ENDED_AT_ONCE:
            p = {"source": "alpaca", "reasons": [f"order {_status(status)} at once by alpaca"],
                 "order": order.to_payload(), "broker": self._broker, "client_order_id": coid,
                 "order_id": oid, "status": _status(status)}
            self._ledger.append("refusal", p)
            return Rejection("alpaca", tuple(p["reasons"]))
        if filled > 0 and res.filled_avg_price is not None:
            price = float(res.filled_avg_price)
            self._ledger.append("fill", {"symbol": order.symbol, "side": "buy", "qty": filled,
                                         "price": price, "order_id": oid, "client_order_id": coid,
                                         "status": _status(status), "broker": self._broker})
            return Fill(order.symbol, "buy", filled, price, 0.0, datetime.now(timezone.utc).date(), 0.0, oid)
        self._ledger.append("note", {"msg": "order submitted, not yet filled", "order_id": oid,
                                     "status": status, "client_order_id": coid, "broker": self._broker})
        return Pending(oid, status)

    @staticmethod
    def _leg_role(leg):
        gr = getattr(leg, "group_role", None)
        if gr:
            return _status(gr)
        t = _status(getattr(leg, "type", None))
        return "stop_loss" if t in ("stop", "stop_limit") else "take_profit" if t == "limit" else "leg"

    def _nested_legs(self, oid):
        """The legs of a bracket parent, asked for by id with nested=True (used when the order by client id
        came back without them). Errors propagate: refresh_pending reports them and the order stays open."""
        flt = (self._nested_builder or _nested_filter)()
        res = self._client.get_order_by_id(oid, filter=flt)
        return list(getattr(res, "legs", None) or [])

    def _refresh_bracket(self, coid, e):
        """_refresh_one for a bracket. Writes the entry's new fill and each exit leg's new fill (a "fill"
        record, side sell, leg "stop_loss"/"take_profit", client_order_id the parent's), once each; writes
        one "order_final" note when the entry and every leg are final (an entry that never filled needs no
        legs). Until then the status it returns is BRACKET_OPEN, so refresh_pending keeps it open."""
        res = self._client.get_order_by_client_id(coid)
        status, oid = _status(res.status), str(res.id)
        cum = float(res.filled_qty or 0)
        wrote = False
        if cum > e["qty"] + _EPS and res.filled_avg_price is not None:
            dq = cum - e["qty"]
            price = (cum * float(res.filled_avg_price) - e["notional"]) / dq
            self._ledger.append("fill", {
                "symbol": e["order"]["symbol"], "side": e["order"]["side"], "qty": dq, "price": price,
                "order_id": oid, "client_order_id": coid, "status": status,
                "cumulative_qty": cum, "cumulative_avg_price": float(res.filled_avg_price),
                "broker": self._broker})
            wrote = True
        legs = list(getattr(res, "legs", None) or [])
        if not legs and cum > _EPS:
            legs = self._nested_legs(oid)
        summary = []
        for leg in legs:
            role = self._leg_role(leg)
            prev = e["legs"].get(role, {"qty": 0.0, "notional": 0.0})
            lcum = float(leg.filled_qty or 0)
            if lcum > prev["qty"] + _EPS and leg.filled_avg_price is not None:
                dq = lcum - prev["qty"]
                self._ledger.append("fill", {
                    "symbol": e["order"]["symbol"], "side": _status(leg.side) if leg.side else "sell",
                    "qty": dq, "price": (lcum * float(leg.filled_avg_price) - prev["notional"]) / dq,
                    "order_id": str(leg.id), "client_order_id": coid, "status": _status(leg.status),
                    "leg": role, "cumulative_qty": lcum, "cumulative_avg_price": float(leg.filled_avg_price),
                    "broker": self._broker})
                wrote = True
            summary.append({"role": role, "order_id": str(leg.id), "status": _status(leg.status),
                            "filled_qty": lcum})
        entry_final = status in FINAL_STATUSES
        legs_final = all(x["status"] in FINAL_STATUSES for x in summary) if summary else cum <= _EPS
        if entry_final and legs_final:
            self._ledger.append("note", {
                "msg": "order_final", "status": status, "order_id": oid, "client_order_id": coid,
                "filled_qty": cum, "avg_price": None if res.filled_avg_price is None
                else float(res.filled_avg_price), "legs": summary, "broker": self._broker})
            return True, status
        if not wrote and e.get("unknown") and not e["order_id"]:
            self._ledger.append("note", {"msg": ORDER_FOUND, "order_id": oid, "status": status,
                                         "client_order_id": coid, "broker": self._broker})
        return wrote, (BRACKET_OPEN if entry_final else status)

    def _prefix_orders(self, prefix, since=None, now=None):
        """[(order, owning client_order_id, is_leg)] for every order of the prefix, legs included, read
        from the account in ONE request (status all, nested, limit ORDERS_PAGE_MAX, submitted after
        `since`, default `now` minus LOOKBACK_DAYS days). A full page, a read error or a bad prefix raises
        AdapterError: a partial list is never returned. A leg has its own generated id, so it belongs to
        the prefix through its parent: nested under it, or listed alone with the parent's group_id."""
        why = _prefix_reason(prefix)
        if why:
            raise AdapterError(why)
        now = now or datetime.now(timezone.utc)
        after = since or now - timedelta(days=LOOKBACK_DAYS)
        try:
            flt = (self._filter_builder or _orders_filter)(
                status="all", nested=True, limit=ORDERS_PAGE_MAX, after=after)
            orders = list(self._client.get_orders(filter=flt))
        except Exception as e:
            raise AdapterError(f"orders could not be listed: {type(e).__name__}")
        if len(orders) >= ORDERS_PAGE_MAX:
            raise AdapterError(f"{len(orders)} orders: a full page, more may exist; not listed")
        out, seen, groups = [], set(), {}
        for o in orders:
            coid = str(getattr(o, "client_order_id", "") or "")
            if not coid.startswith(prefix):
                continue
            if getattr(o, "group_id", None) is not None:
                groups[o.group_id] = coid
            if str(o.id) not in seen:
                seen.add(str(o.id))
                out.append((o, coid, False))
            for leg in getattr(o, "legs", None) or []:
                if str(leg.id) not in seen:
                    seen.add(str(leg.id))
                    out.append((leg, coid, True))
        for o in orders:     # a leg listed on its own: its group_id is its parent's
            g = getattr(o, "group_id", None)
            if g is not None and g in groups and str(o.id) not in seen:
                seen.add(str(o.id))
                out.append((o, groups[g], True))
        return out

    def _net_from_fills(self, prefix, since, now, net):
        """`net(rows)` of the prefix's orders. The default window starts at a moment of the day, so it can hold a
        sell and not the buy before it; `net` then raises NetShortError and the orders are read again from further
        back, WIDER_DAYS in order. Still net short at the widest, any other AdapterError, or a given `since`: raises."""
        now = now or datetime.now(timezone.utc)
        starts = [since] if since else [now - timedelta(days=n) for n in (LOOKBACK_DAYS, *WIDER_DAYS)]
        for after in starts[:-1]:
            try:
                return net(self._prefix_orders(prefix, after, now))
            except NetShortError:
                continue
        return net(self._prefix_orders(prefix, starts[-1], now))

    @staticmethod
    def _view(o, owner, is_leg):
        f = lambda x: None if x is None else float(x)       # noqa: E731
        role = getattr(o, "group_role", None)
        typ = getattr(o, "type", None)
        return {"order_id": str(o.id), "client_order_id": str(getattr(o, "client_order_id", "") or ""),
                "parent_client_order_id": owner, "symbol": _norm_symbol(o), "side": _status(o.side),
                "qty": f(o.qty), "filled_qty": float(o.filled_qty or 0), "status": _status(o.status),
                "type": None if typ is None else _status(typ), "role": None if not role else _status(role),
                "is_leg": is_leg, "stop_price": f(getattr(o, "stop_price", None)),
                "limit_price": f(getattr(o, "limit_price", None))}

    def open_orders_by_prefix(self, prefix, since=None, now=None):
        """Read-only. Orders still open at the broker (status not final) whose client_order_id starts with
        the prefix, their open legs included (a leg's parent_client_order_id is its parent's id). Each is a
        dict: order_id, client_order_id, parent_client_order_id, symbol, side, qty, filled_qty, status, type,
        role, is_leg, stop_price, limit_price. Reads as _prefix_orders says: from `since` (default
        LOOKBACK_DAYS days back), at most ORDERS_PAGE_MAX orders; AdapterError rather than a partial list."""
        return [self._view(o, owner, leg) for o, owner, leg in self._prefix_orders(prefix, since, now)
                if _status(o.status) not in FINAL_STATUSES]

    def positions_by_prefix(self, prefix, since=None, now=None):
        """Read-only. Net long positions of the prefix, {symbol: {"qty": net shares, "avg_entry_price":
        average price of its buys}}, from the prefix's own filled quantities (buys minus sells, entry and
        exit legs, partial fills of cancelled orders included), never from the account's position list.
        Flat symbols are left out. Same reading window and limit as open_orders_by_prefix, read again from
        further back when it cuts a buy from its sell (_net_from_fills). AdapterError on a net short that stays
        (or with a given `since`) and on a filled order with no price."""
        return self._net_from_fills(prefix, since, now, self._net_shares)

    @staticmethod
    def _net_shares(rows):
        buys, cost, sells = {}, {}, {}
        for o, _owner, _leg in rows:
            q = float(o.filled_qty or 0)
            if q <= _EPS:
                continue
            if o.filled_avg_price is None:
                raise AdapterError("a filled order has no average price; positions not computed")
            sym = _norm_symbol(o)
            if _status(o.side) == "sell":
                sells[sym] = sells.get(sym, 0.0) + q
            else:
                buys[sym] = buys.get(sym, 0.0) + q
                cost[sym] = cost.get(sym, 0.0) + q * float(o.filled_avg_price)
        out = {}
        for sym in set(buys) | set(sells):
            net = round(buys.get(sym, 0.0) - sells.get(sym, 0.0), 9)
            if net < -_EPS:
                raise NetShortError(f"{sym}: sells exceed buys (net short); the reading window may cut the buy")
            if net > _EPS:
                out[sym] = {"qty": net, "avg_entry_price": cost[sym] / buys[sym]}
        return out

    def _cancel_refusal(self, order_id, prefix, reasons):
        self._ledger.append("refusal", {"source": "broker", "reasons": list(reasons), "action": "cancel",
                                        "order_id": _json_safe(order_id), "prefix": _json_safe(prefix),
                                        "broker": self._broker})
        return CancelResult(False, order_id if isinstance(order_id, str) else None, None, "", tuple(reasons))

    def cancel_by_id(self, order_id, prefix, now=None):
        """Cancel ONE open order by its broker order id, only if its client_order_id (a leg's parent's)
        starts with the prefix. Any other order, an unknown id or an order no longer open is a refusal
        (a "refusal" record, nothing sent). Bypasses the governor and the stop flag (a cancel can only
        reduce risk); the request and its result are ledger notes. Raises AdapterError, sending nothing,
        when the orders cannot be listed (see _prefix_orders)."""
        why = _prefix_reason(prefix)
        if why:
            return self._cancel_refusal(order_id, prefix, [why])
        if not isinstance(order_id, str) or not order_id.strip():
            return self._cancel_refusal(order_id, prefix, ["order_id must be a non-empty string"])
        mine = {str(o.id): (o, owner, leg) for o, owner, leg in self._prefix_orders(prefix, now=now)}
        if order_id not in mine:
            return self._cancel_refusal(order_id, prefix, ["no order with that id carries the prefix"])
        o, owner, leg = mine[order_id]
        key = "leg_order_id" if leg else "order_id"    # a leg's id must not stand for its parent's in the ledger
        seen = _status(o.status)
        if seen in FINAL_STATUSES:
            if seen not in CLOSED_STATUSES:    # replaced: a live successor exists, so this is not a clean close
                return self._cancel_refusal(order_id, prefix, ["the order is not open"])
            # The broker closed it before we looked (the partner leg's cancel took it): nothing to cancel, not a failure.
            self._ledger.append("note", {"msg": "cancel_result", "result": ALREADY_CLOSED, key: order_id,
                                         "client_order_id": owner, "broker": self._broker, "status": seen})
            e = self._open_orders().get(owner)
            if e is not None:
                try:
                    self._refresh_one(owner, e)
                except Exception:
                    pass
            return CancelResult(True, order_id, owner, ALREADY_CLOSED, ())
        self._ledger.append("note", {"msg": "cancel_requested", key: order_id,
                                     "client_order_id": owner, "broker": self._broker})
        status_read = None
        try:
            self._client.cancel_order_by_id(order_id)
            result, ok = "cancel accepted", True
        except Exception as ex:
            result, ok = f"cancel failed: {type(ex).__name__}", False
            # A refused cancel of a leg the broker has already closed (the other leg's cancel took it) is not a
            # failure: read the order's status to tell the two apart. A read that fails, or a status that is
            # still open, leaves the failure as it is.
            try:
                got = self._client.get_order_by_id(order_id)
                # the read must be of the order asked about, else it says nothing about it
                status_read = _status(got.status) if str(getattr(got, "id", None)) == order_id else None
            except Exception:
                status_read = None
            if status_read in CLOSED_STATUSES:
                result, ok = ALREADY_CLOSED, True
        note = {"msg": "cancel_result", "result": result, key: order_id, "client_order_id": owner,
                "broker": self._broker}
        if result == ALREADY_CLOSED:
            note["status"] = status_read
        self._ledger.append("note", note)
        e = self._open_orders().get(owner)
        if e is not None:
            try:   # record any fill and the final status of an order this ledger follows
                self._refresh_one(owner, e)
            except Exception:
                pass
        return CancelResult(ok, order_id, owner, result, () if ok else (result,))

    def sell_by_prefix(self, symbol, qty, est_price, client_order_id, prefix, now=None, why=None):
        """Sell whole shares of a prefix position as a plain market sell with the caller's prefixed
        client_order_id (for the flatten job). Refuses (a "refusal" record, nothing sent) a qty above the
        prefix's net position in the symbol, whatever else the account holds. Goes through submit(), so the
        governor, the stop flag and the ledger apply. AdapterError when positions cannot be read. `why` (spec 42,
        A6) is the exit's reason, written on the "order" record when one is written; none, and the record is as
        before."""
        exit_why = why                    # `why` is reused below for the reasons of a refusal
        pre = _safe_order(symbol, "sell", qty, est_price)
        reasons = []
        why = _prefix_reason(prefix)
        if why:
            reasons.append(why)
        elif (why := _coid_reason(client_order_id, prefix)):
            reasons.append(why)
        if not isinstance(symbol, str) or not symbol.strip():
            reasons.append("symbol must be a non-empty string")
        if not _whole_qty(qty):
            reasons.append("qty must be a whole number of shares, 1 or more")
        if not _good_number(est_price):
            reasons.append("est_price must be a positive finite number (a price)")
        coid = client_order_id if isinstance(client_order_id, str) else None
        if not reasons:
            held = self.positions_by_prefix(prefix, now=now).get(symbol, {}).get("qty", 0.0)
            if qty > held + _EPS:
                reasons.append(f"qty exceeds the prefix's net position in {symbol} ({held:g})")
        if reasons:
            return self._refuse("broker", reasons, pre, coid)
        if exit_why is None:
            return self.submit(Order(symbol, "sell", int(qty), float(est_price)), client_order_id=client_order_id)
        return self.submit(Order(symbol, "sell", int(qty), float(est_price)), client_order_id=client_order_id,
                           why=exit_why)

    # -- crypto (spec 37, chunk 37.5) ---------------------------------------------------------------------
    # Crypto orders are market, or stop_limit for the resting stop; gtc only; fractional qty sent as a string;
    # no bracket or OCO. Paper only: every method below calls _crypto_paper_reason() before anything is sent.
    # A buy goes through the STOP flag and the governor; a sell and a cancel only reduce risk and bypass both
    # (as cancel_by_id does), but a sell can be capped by max_qty so it never exceeds what the caller holds.
    _crypto_builder = None      # tests inject a builder (fields dict -> request); None means _alpaca_crypto_request

    def _crypto_paper_reason(self):
        if getattr(self, "_paper_only", False) is not True or getattr(self._client, "paper", True) is False:
            return "paper only: this adapter will not send to a non-paper client"
        return None

    def _crypto_send(self, order, coid, fields, sent):
        """Ledger-first send of one crypto order whose checks have passed. Same outcomes as submit():
        Fill, Pending (also an outcome-unknown send) or Rejection (ended at once by Alpaca). An order whose `sent`
        carries probe true (chunk 37.23) labels its refusal and fill records the same way."""
        label = {"probe": True} if sent.get("probe") is True else {}
        self._ledger.append("order", {"order": order.to_payload(), "broker": self._broker,
                                      "client_order_id": coid, **sent})
        try:   # building the request sends nothing: a failure here is a plain refusal
            req = (self._crypto_builder or _alpaca_crypto_request)(fields)
        except Exception as e:
            return self._refuse("alpaca", [f"request could not be built: {type(e).__name__}"], order, coid)
        try:
            res = self._client.submit_order(order_data=req)
        except Exception as e:     # D27: Alpaca may have taken it; refresh_pending looks it up
            self._ledger.append("note", {"msg": UNKNOWN, "error": type(e).__name__,
                                         **self._remember_send_error(coid, e),
                                         "client_order_id": coid, "broker": self._broker})
            return Pending(None, UNKNOWN)
        oid, status = str(res.id), str(getattr(res.status, "value", res.status))
        filled = float(res.filled_qty or 0)
        if filled <= 0 and _status(status) in ENDED_AT_ONCE:
            p = {"source": "alpaca", "reasons": [f"order {_status(status)} at once by alpaca"],
                 "order": order.to_payload(), "broker": self._broker, "client_order_id": coid,
                 "order_id": oid, "status": _status(status), **label}
            self._ledger.append("refusal", p)
            return Rejection("alpaca", tuple(p["reasons"]))
        if filled > 0 and res.filled_avg_price is not None:
            price = float(res.filled_avg_price)
            self._ledger.append("fill", {"symbol": order.symbol, "side": order.side, "qty": filled,
                                         "price": price, "order_id": oid, "client_order_id": coid,
                                         "status": _status(status), "broker": self._broker, **label})
            return Fill(order.symbol, order.side, filled, price, 0.0, datetime.now(timezone.utc).date(), 0.0, oid)
        self._ledger.append("note", {"msg": "order submitted, not yet filled", "order_id": oid,
                                     "status": status, "client_order_id": coid, "broker": self._broker})
        return Pending(oid, status)

    def _crypto_checks(self, symbol, qty, client_order_id):
        """(Decimal qty, reasons) common to every crypto order."""
        reasons = []
        if not isinstance(symbol, str) or not _CRYPTO_SYM.match(symbol):
            reasons.append("symbol must be a crypto pair like BTC/USD")
        d, why = _crypto_qty(qty)
        if why:
            reasons.append(why)
        if not (isinstance(client_order_id, str) and 0 < len(client_order_id) <= MAX_COID_LEN):
            reasons.append("client_order_id must be a string of 1 to 128 characters")
        paper = self._crypto_paper_reason()
        if paper:
            reasons.append(paper)
        return d, reasons

    def submit_crypto_buy(self, symbol, qty, client_order_id, *, est_price, stop_price=None, gov_state=None):
        """A crypto market buy, gtc, qty a fractional string. Same STOP flag, governor and ledger-first "order"
        record as submit_bracket. est_price (a positive number, Decimal or string) is the price the governor
        judges the order at; stop_price (optional) also applies the governor's risk-per-trade limb. gov_state: the
        pot's own account_state dict, judged instead of the account's (a copy; the account is not read).
        Returns Pending, Fill or Rejection. Ledger "order" record: sent_as "qty", qty_str, type "market"."""
        pre = _safe_order(symbol, "buy", _json_safe(qty if isinstance(qty, (int, str)) else None), None, "crypto")
        coid = client_order_id if isinstance(client_order_id, str) else None
        if is_stopped(self._stop_path):   # fail closed; cancels are not affected
            return self._refuse("stop", ["stop flag is set (or unreadable): no new orders"], pre, coid)
        d, reasons = self._crypto_checks(symbol, qty, client_order_id)
        px, why = _dec(est_price, "est_price")
        if why:
            reasons.append(why)
        sp = None
        if stop_price is not None:
            sp, why = _dec(stop_price, "stop_price")
            if why:
                reasons.append(why)
            elif px is not None and sp >= px:
                reasons.append("stop_price must be below est_price")
        if reasons:
            return self._refuse("broker", reasons, pre, coid)
        order = Order(symbol, "buy", float(d), float(px), asset_class="crypto")
        try:
            gov = order.to_governor()
            if sp is not None:
                gov["stop_price"] = float(sp)
            state = (self._gov_state({symbol: float(px)}, "buy") if gov_state is None else dict(gov_state))
            decision = check(gov, state, self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}"], order, coid)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order, coid, facts=decision.facts)
        sent = {"sent_as": "qty", "type": "market", "qty_str": _plain(d)}
        return self._crypto_send(order, coid, crypto_request_fields(symbol, "buy", d, coid), sent)

    def submit_crypto_probe_buy(self, symbol, qty, limit_price, client_order_id, *, probe_prefix, gov_state=None):
        """The labelled probe of a broker that keeps refusing (chunk 37.23): ONE crypto limit buy, gtc, far below the
        market so that it cannot fill. The client order id must start with `probe_prefix`, which the caller builds
        from its pot's prefix and which must end with "probe-". Same
        STOP flag, governor (judged at the limit price, no stop_price: it is not an entry) and ledger-first "order"
        record as submit_crypto_buy; every record it writes carries probe true. A refusal (stop flag, governor, a
        bad argument) sends nothing and writes a "refusal" with probe true. Returns Pending, Fill or Rejection.
        Ledger "order" record: sent_as "qty", type "limit", qty_str, limit_price, probe true. The caller cancels it
        by order id when Alpaca takes it; this method never cancels."""
        pre = _safe_order(symbol, "buy", _json_safe(qty if isinstance(qty, (int, str)) else None), None, "crypto")
        coid = client_order_id if isinstance(client_order_id, str) else None
        if is_stopped(self._stop_path):   # fail closed; cancels are not affected
            return self._refuse("stop", ["stop flag is set (or unreadable): no new orders"], pre, coid, probe=True)
        d, reasons = self._crypto_checks(symbol, qty, client_order_id)
        lp, why = _dec(limit_price, "limit_price")
        if why:
            reasons.append(why)
        if not (isinstance(probe_prefix, str) and probe_prefix.endswith("probe-") and len(probe_prefix) > len("probe-")):
            reasons.append("probe_prefix must be a prefix that ends with probe-")
        elif coid is None or not coid.startswith(probe_prefix):
            reasons.append(f"a probe's client_order_id must start with {probe_prefix}")
        if reasons:
            return self._refuse("broker", reasons, pre, coid, probe=True)
        order = Order(symbol, "buy", float(d), float(lp), asset_class="crypto", order_type="limit")
        try:
            state = (self._gov_state({symbol: float(lp)}, "buy") if gov_state is None else dict(gov_state))
            decision = check(order.to_governor(), state, self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}"], order, coid, probe=True)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order, coid, probe=True, facts=decision.facts)
        sent = {"sent_as": "qty", "type": "limit", "qty_str": _plain(d), "limit_price": _plain(lp), "probe": True}
        return self._crypto_send(order, coid, crypto_request_fields(symbol, "buy", d, coid, limit_price=lp), sent)

    def submit_crypto_stop_limit_sell(self, symbol, qty, stop_price, limit_price, client_order_id, max_qty=None,
                                      why=None):
        """A resting crypto stop-limit sell, gtc. Refuses (a "refusal" record, nothing sent) a non-crypto symbol,
        qty <= 0, a stop or limit that is not a positive number, limit_price above stop_price, and, with max_qty,
        a qty above it. Bypasses the governor and the STOP flag (it only reduces risk). Ledger "order" record:
        sent_as "stop_limit" with stop_price, limit_price, qty_str, and `why` when given (spec 42, A6). Returns
        Pending, Fill or Rejection."""
        exit_why = why                    # `why` is reused below for the reasons of a refusal
        pre = _safe_order(symbol, "sell", _json_safe(qty if isinstance(qty, (int, str)) else None), None, "crypto")
        coid = client_order_id if isinstance(client_order_id, str) else None
        d, reasons = self._crypto_checks(symbol, qty, client_order_id)
        sp, why = _dec(stop_price, "stop_price")
        if why:
            reasons.append(why)
        lp, why = _dec(limit_price, "limit_price")
        if why:
            reasons.append(why)
        if sp is not None and lp is not None and lp > sp:
            reasons.append("limit_price must not be above stop_price (a sell stop-limit)")
        reasons += self._max_qty_reason(d, max_qty)
        if reasons:
            return self._refuse("broker", reasons, pre, coid)
        order = Order(symbol, "sell", float(d), float(sp), asset_class="crypto", order_type="stop_limit")
        sent = {"sent_as": "stop_limit", "type": "stop_limit", "qty_str": _plain(d),
                "stop_price": _plain(sp), "limit_price": _plain(lp)}
        if (why_field := _why_field(exit_why)) is not None:
            sent["why"] = why_field
        return self._crypto_send(order, coid, crypto_request_fields(symbol, "sell", d, coid, sp, lp), sent)

    def submit_crypto_market_sell(self, symbol, qty, client_order_id, max_qty=None, why=None):
        """A crypto market sell, gtc (the target sell and the flatten). Same refusals as the stop-limit sell
        (symbol, qty, max_qty), no prices. Bypasses the governor and the STOP flag (it only reduces risk).
        Ledger "order" record: sent_as "qty", type "market", qty_str, and `why` when given (spec 42, A6).
        Returns Pending, Fill or Rejection."""
        pre = _safe_order(symbol, "sell", _json_safe(qty if isinstance(qty, (int, str)) else None), None, "crypto")
        coid = client_order_id if isinstance(client_order_id, str) else None
        d, reasons = self._crypto_checks(symbol, qty, client_order_id)
        reasons += self._max_qty_reason(d, max_qty)
        if reasons:
            return self._refuse("broker", reasons, pre, coid)
        order = Order(symbol, "sell", float(d), None, asset_class="crypto")
        sent = {"sent_as": "qty", "type": "market", "qty_str": _plain(d)}
        if (why_field := _why_field(why)) is not None:
            sent["why"] = why_field
        return self._crypto_send(order, coid, crypto_request_fields(symbol, "sell", d, coid), sent)

    @staticmethod
    def _max_qty_reason(d, max_qty):
        if max_qty is None or d is None:
            return []
        m, why = _dec(max_qty, "max_qty", positive=False)
        if why:
            return [why]
        return [f"qty exceeds max_qty ({_plain(m)}): crypto cannot be sold short"] if d > m else []

    def cancel_order_by_id(self, order_id, prefix=None):
        """Cancel ONE order by its broker order id. With a prefix, the order is read first and refused (a "refusal"
        record, nothing sent) unless its client_order_id starts with it. Bypasses the governor and the stop flag.
        Writes "cancel_requested" and "cancel_result" notes (key order_id, client_order_id when known). Returns
        CancelResult; ok means Alpaca accepted the cancel, not that the order is canceled: call confirm_cancel."""
        reasons = []
        paper = self._crypto_paper_reason()
        if paper:
            reasons.append(paper)
        if not isinstance(order_id, str) or not order_id.strip():
            reasons.append("order_id must be a non-empty string")
        coid = None
        if not reasons and prefix is not None:
            why = _prefix_reason(prefix)
            if why:
                reasons.append(why)
            else:
                try:
                    coid = str(self._client.get_order_by_id(order_id).client_order_id or "")
                except Exception as ex:
                    reasons.append(f"order could not be read: {type(ex).__name__}")
                else:
                    if not coid.startswith(prefix):
                        reasons.append("the order does not carry the prefix")
        if reasons:
            return self._cancel_refusal(order_id, prefix, reasons)
        base = {"order_id": order_id, "broker": self._broker, **({"client_order_id": coid} if coid else {})}
        self._ledger.append("note", {"msg": "cancel_requested", **base})
        try:
            self._client.cancel_order_by_id(order_id)
            result, ok = "cancel accepted", True
        except Exception as ex:
            result, ok = f"cancel failed: {type(ex).__name__}", False
        self._ledger.append("note", {"msg": "cancel_result", "result": result, **base})
        return CancelResult(ok, order_id, coid, result, () if ok else (result,))

    def confirm_cancel(self, order_id, tries=CANCEL_TRIES, wait_s=CANCEL_WAIT_S, sleep=time.sleep):
        """Read the order by id until its status is final (canceled, filled, expired, rejected, replaced) or
        `tries` reads are used, calling sleep(wait_s) between reads. Read errors count as a try. Returns
        CancelConfirm(confirmed, status, tries, filled_qty); confirmed is True for any final status, so check
        status == "canceled" (a "filled" stop means the coin is already sold). Writes one "cancel_confirmed" or
        "cancel_unconfirmed" note. Read only."""
        status, filled, n = "", "0", 0
        for i in range(max(1, int(tries))):
            n = i + 1
            try:
                o = self._client.get_order_by_id(order_id)
                status, filled = _status(o.status), str(o.filled_qty or "0")
                if status in FINAL_STATUSES:
                    break
            except Exception as ex:
                status = ""
            if i + 1 < tries:
                sleep(wait_s)
        ok = status in FINAL_STATUSES
        self._ledger.append("note", {"msg": "cancel_confirmed" if ok else "cancel_unconfirmed", "order_id": order_id,
                                     "status": status, "tries": n, "filled_qty": filled, "broker": self._broker})
        return CancelConfirm(ok, status, n, filled)

    def crypto_positions_by_prefix(self, prefix, fee_taker_bps=0, since=None, now=None):
        """Read-only. The prefix's own crypto holdings, from its filled orders, in Decimal:
        {"BTC/USD": {"gross_qty", "net_qty", "avg_entry_price"}}. gross_qty is buys' filled_qty minus sells'
        (what Alpaca reports as filled). net_qty is what is actually held: Alpaca takes the buy fee in the coin,
        so each buy counts filled_qty * (1 - fee_taker_bps/10000) (pass the costs file's fee_taker_bps; 0 means
        none), rounded down to 9 places; this is the quantity to sell. avg_entry_price is the buys' average.
        Flat coins are left out; stock symbols (no "/") are ignored. Same window and fail-closed rules as
        positions_by_prefix: AdapterError on a net short (more than 1e-8 below zero), a filled order with no
        price, a full page, a read error. The stock positions_by_prefix is unchanged."""
        fee, why = _dec(fee_taker_bps, "fee_taker_bps", positive=False)
        if why or fee < 0 or fee >= 10000:
            raise AdapterError(why or "fee_taker_bps must be from 0 to under 10000")
        keep = Decimal(1) - fee / Decimal(10000)
        return self._net_from_fills(prefix, since, now, lambda rows: self._net_coins(rows, keep))

    @staticmethod
    def _net_coins(rows, keep):
        gross, net, cost, bought = {}, {}, {}, {}
        for o, _owner, _leg in rows:
            sym = _norm_symbol(o)
            if "/" not in sym:
                continue
            q = Decimal(str(o.filled_qty or 0))
            if q <= 0:
                continue
            if o.filled_avg_price is None:
                raise AdapterError("a filled order has no average price; positions not computed")
            if _status(o.side) == "sell":
                gross[sym] = gross.get(sym, Decimal(0)) - q
                net[sym] = net.get(sym, Decimal(0)) - q
            else:
                gross[sym] = gross.get(sym, Decimal(0)) + q
                net[sym] = net.get(sym, Decimal(0)) + q * keep
                bought[sym] = bought.get(sym, Decimal(0)) + q
                cost[sym] = cost.get(sym, Decimal(0)) + q * Decimal(str(o.filled_avg_price))
        out, grain = {}, Decimal(1).scaleb(-CRYPTO_QTY_PLACES)
        for sym in gross:
            n = net[sym].quantize(grain, rounding=ROUND_DOWN)
            if n < Decimal("-0.00000001"):
                raise NetShortError(f"{sym}: sells exceed buys (net short); the reading window may cut the buy")
            if n > 0:
                out[sym] = {"gross_qty": gross[sym], "net_qty": n, "avg_entry_price": cost[sym] / bought[sym]}
        return out

    # -- two-leg spreads (plan 43, chunk 43.7) --------------------------------------------------------------
    _spread_builder = None      # tests inject a builder (fields dict -> request); None means _alpaca_spread_request

    def _spread_reasons(self, o, prefix):
        r = []
        why = _prefix_reason(prefix)
        if why:
            r.append(why)
        elif (why := _coid_reason(o.coid, prefix)):
            r.append(why)
        paper = self._crypto_paper_reason()
        if paper:
            r.append(paper)
        if o.intent not in ("open", "close"):
            r.append("intent must be open or close")
        if o.net_side not in ("debit", "credit"):
            r.append("net_side must be debit or credit")
        if o.right not in ("call", "put"):
            r.append("right must be call or put")
        if not _whole_qty(o.qty) or not isinstance(o.qty, int):
            r.append("qty must be a whole number of contracts, 1 or more")
        if not _good_number(o.limit_net) or not _cents(o.limit_net):
            r.append("limit_net must be a positive number in whole cents")
        if isinstance(o.max_loss_usd, bool) or not isinstance(o.max_loss_usd, (int, float)) \
                or not math.isfinite(o.max_loss_usd) or o.max_loss_usd < 0:
            r.append("max_loss_usd must be a number, 0 or more")
        for name in ("long_symbol", "short_symbol", "underlying", "expiry"):
            if not isinstance(getattr(o, name), str) or not getattr(o, name).strip():
                r.append(f"{name} must be a non-empty string")
        if o.intent == "open" and (o.target_net is None or o.stop_net is None or not o.exit_by):
            r.append("an opening order needs target_net, stop_net and exit_by")
        if not r:
            try:
                from engine.governor import spread_key
                if o.unit != spread_key(o.to_governor()):
                    r.append("unit does not match the spread's underlying, expiry, right and strikes")
            except Exception as e:
                r.append(f"unit key could not be built: {type(e).__name__}")
        return r

    def _spread_refuse(self, source, reasons, o, coid=None, **extra):
        p = {"source": source, "reasons": list(reasons), "order": o.to_payload(self._broker), "broker": self._broker, **extra}
        if coid:
            p["client_order_id"] = coid
        self._ledger.append("refusal", p)
        return Rejection(source, tuple(reasons))

    def submit_spread(self, o, prefix, gov_state):
        """Send one two-leg limit order (day) for a SpreadOrder, open or close, and write it to the ledger.
        Refuses (a "refusal" record, nothing sent) unless the client is paper, the coid starts with `prefix`, the
        fields are well formed, the STOP flag is clear (an open only: a close reduces risk), and
        engine.governor.check_spread(o.to_governor(), gov_state, the broker's limits) allows it. gov_state is the
        pot's account_state (a copy is judged; the account is not read). Then ledger-first: the "order" record,
        then the send. Returns Pending (accepted, or an outcome-unknown send), Fill (filled at once, with the
        legs) or Rejection. The sign of a credit's limit price is unconfirmed (see _mleg_limit_price)."""
        coid = o.coid if isinstance(o.coid, str) else None
        try:
            if getattr(o, "intent", None) == "open" and is_stopped(self._stop_path):
                return self._spread_refuse("stop", ["stop flag is set (or unreadable): no new orders"], o, coid)
            reasons = self._spread_reasons(o, prefix)
            if reasons:
                return self._spread_refuse("broker", reasons, o, coid)
            if not isinstance(gov_state, dict):
                return self._spread_refuse("broker", ["gov_state (the pot's account_state) is required"], o, coid)
            decision = check_spread(o.to_governor(), dict(gov_state), self._limits)
        except Exception as e:  # fail closed
            return self._spread_refuse("governor", [f"error before check: {type(e).__name__}"], o, coid)
        if not decision.allowed:
            return self._spread_refuse("governor", decision.reasons, o, coid)
        fields = spread_request_fields(o)
        self._ledger.append("order", o.to_payload(self._broker))
        try:   # building the request sends nothing: a failure here is a plain refusal
            req = (self._spread_builder or _alpaca_spread_request)(fields)
        except Exception as e:
            return self._spread_refuse("alpaca", [f"request could not be built: {type(e).__name__}"], o, coid)
        try:
            res = self._client.submit_order(order_data=req)
        except Exception as e:     # D27: Alpaca may have taken it; refresh_pending looks it up
            self._ledger.append("note", {"msg": UNKNOWN, "error": type(e).__name__,
                                         **self._remember_send_error(coid, e),
                                         "client_order_id": coid, "broker": self._broker})
            return Pending(None, UNKNOWN)
        oid, status = str(res.id), str(getattr(res.status, "value", res.status))
        filled = float(res.filled_qty or 0)
        if filled <= 0 and _status(status) in ENDED_AT_ONCE:
            return self._spread_refuse("alpaca", [f"order {_status(status)} at once by alpaca"], o, coid,
                                       order_id=oid, status=_status(status))
        if filled > 0:
            e = {"qty": 0.0, "long_notional": 0.0, "short_notional": 0.0, "uneven": None,
                 "order": o.to_payload(self._broker), "order_id": oid}
            try:
                wrote, _blocked = self._spread_record(coid, e, _status(status), filled, list(getattr(res, "legs", None) or []))
            except Exception:
                wrote = False
            if wrote:
                last = [r["payload"] for r in self._ledger if r["kind"] == "fill"
                        and r["payload"].get("client_order_id") == coid]
                if last:
                    f = last[-1]
                    return Fill(o.unit, "buy" if o.intent == "open" else "sell", f["qty"], f["net_price"], 0.0,
                                datetime.now(timezone.utc).date(), 0.0, oid)
        self._ledger.append("note", {"msg": "order submitted, not yet filled", "order_id": oid,
                                     "status": status, "client_order_id": coid, "broker": self._broker})
        return Pending(oid, status)

    def _spread_legs(self, e, legs):
        """(long_qty, long_avg, short_qty, short_avg) from an order's legs matched by symbol, or None when a
        leg is missing or one of them filled with no price."""
        want = {str(e["order"]["long_symbol"]).strip().upper(): "long", str(e["order"]["short_symbol"]).strip().upper(): "short"}
        got = {}
        for lg in legs:
            side = want.get(str(getattr(lg, "symbol", "")).strip().upper())
            if side is None or side in got:
                return None
            q = float(getattr(lg, "filled_qty", 0) or 0)
            px = getattr(lg, "filled_avg_price", None)
            if q > _EPS and px is None:
                return None
            got[side] = (q, None if px is None else float(px), getattr(lg, "filled_at", None))
        if set(got) != {"long", "short"}:
            return None
        return got

    def _spread_record(self, coid, e, status, cum, legs):
        """Write what is new for one spread order: a "fill" record for each new filled quantity and, once the
        status is final and the legs agree, one "order_final" note. Returns (wrote, blocked): blocked is True when
        the legs could not be recorded (missing, no price, or filled unevenly): nothing is written for them,
        a warning is noted once and reported, and the order stays open (fail closed: never half a unit)."""
        o = e["order"]
        wrote = blocked = False
        got = self._spread_legs(e, legs) if legs else ({"long": (0.0, None, None), "short": (0.0, None, None)}
                                                       if cum <= _EPS else None)
        if got is None:
            blocked = True
            self._spread_warn(coid, e, None, None, "legs missing or unmatched")
        else:
            lq, sq = got["long"][0], got["short"][0]
            if abs(lq - sq) > _EPS:
                blocked = True
                self._spread_warn(coid, e, lq, sq, "legs filled unevenly")
            elif lq > e["qty"] + _EPS:
                dq = lq - e["qty"]
                lpx = (lq * got["long"][1] - e["long_notional"]) / dq
                spx = (lq * got["short"][1] - e["short_notional"]) / dq
                net = lpx - spx if o["net_side"] == "debit" else spx - lpx
                at = max((x for x in (got["long"][2], got["short"][2]) if x is not None), default=None, key=str)
                self._ledger.append("fill", {
                    "client_order_id": coid, "intent": o["intent"], "unit": o["unit"], "qty": int(round(dq)),
                    "net_side": o["net_side"], "net_price": max(0.0, round(net, 6)), "long_price": round(lpx, 6),
                    "short_price": round(spx, 6), "fees_usd": 0.0,
                    "filled_at": at.isoformat() if hasattr(at, "isoformat") else (at or datetime.now(timezone.utc).isoformat()),
                    "broker": self._broker})
                e["qty"] += dq
                e["long_notional"] += dq * lpx
                e["short_notional"] += dq * spx
                wrote = True
        if status in FINAL_STATUSES and not blocked:
            self._ledger.append("note", {"msg": "order_final", "client_order_id": coid, "status": status,
                                         "broker": self._broker})
            wrote = True
        return wrote, blocked

    def _spread_warn(self, coid, e, lq, sq, what):
        self._spread_warnings.append((coid, what))
        if e.get("uneven") != (lq, sq):     # one note for each distinct reading, not one for each refresh
            e["uneven"] = (lq, sq)
            self._ledger.append("note", {"msg": SPREAD_UNEVEN, "client_order_id": coid, "reason": what,
                                         "long_filled_qty": lq, "short_filled_qty": sq, "broker": self._broker})

    def _refresh_spread(self, coid, e):
        """_refresh_one for a two-leg order: look it up by client order id, read each leg's filled quantity and
        average price (the legs asked for by id, nested, when the lookup came without them), and write what is
        new through _spread_record. Returns (wrote, status); a final order whose legs cannot be recorded
        answers SPREAD_OPEN so refresh_pending keeps it open."""
        res = self._client.get_order_by_client_id(coid)
        status, oid = _status(res.status), str(res.id)
        cum = float(res.filled_qty or 0)
        legs = list(getattr(res, "legs", None) or [])
        if not legs and cum > _EPS:
            legs = self._nested_legs(oid)
        wrote, blocked = self._spread_record(coid, e, status, cum, legs)
        if blocked:
            return wrote, (SPREAD_OPEN if status in FINAL_STATUSES else status)
        if not wrote and e.get("unknown") and not e["order_id"]:
            self._ledger.append("note", {"msg": ORDER_FOUND, "order_id": oid, "status": status,
                                         "client_order_id": coid, "broker": self._broker})
        return wrote, status

    def spread_units_by_prefix(self, prefix, since=None, now=None):
        """Read-only. {unit key: net contracts} for the prefix, from the account's own filled two-leg orders
        (_prefix_orders, nested): opens minus closes. An order's intent and the unit's bought leg come from its
        legs' position_intent. AdapterError, never a guess, on an uneven leg pair, a leg with no intent or no
        price, a mixed open and close order, or a unit that nets below zero (a close whose open lies before
        `since`). Units that net to zero are left out. Same reading window and limit as positions_by_prefix."""
        return self._net_from_fills(prefix, since, now, self._net_units)

    @staticmethod
    def _net_units(rows):
        from engine.governor import spread_key
        from engine.options import parse_occ
        net = {}
        for o, _owner, is_leg in rows:
            legs = list(getattr(o, "legs", None) or [])
            if is_leg or len(legs) != 2:
                continue
            q = [float(lg.filled_qty or 0) for lg in legs]
            if abs(q[0] - q[1]) > _EPS:
                raise AdapterError("a spread order's legs filled unevenly; units not computed")
            if q[0] <= _EPS:
                continue
            if any(lg.filled_avg_price is None for lg in legs):
                raise AdapterError("a filled spread leg has no average price; units not computed")
            if abs(q[0] - round(q[0])) > _EPS:
                raise AdapterError("a spread order filled a part of a contract; units not computed")
            ints = [_status(getattr(lg, "position_intent", None)) for lg in legs]
            opens = [i.endswith("_to_open") for i in ints]
            closes = [i.endswith("_to_close") for i in ints]
            if not (all(opens) or all(closes)):
                raise AdapterError("a spread order's legs have no consistent open or close intent")
            bought = "buy" if all(opens) else "sell"        # the unit's long leg: bought on open, sold on close
            lg_long = [lg for lg in legs if _status(lg.side) == bought]
            lg_short = [lg for lg in legs if _status(lg.side) != bought]
            if len(lg_long) != 1 or len(lg_short) != 1:
                raise AdapterError("a spread order's legs are not one bought and one sold")
            cl, cs = parse_occ(str(lg_long[0].symbol)), parse_occ(str(lg_short[0].symbol))
            if (cl.root, cl.expiry, cl.right) != (cs.root, cs.expiry, cs.right):
                raise AdapterError("a spread order's legs differ in underlying, expiry or right")
            key = spread_key({"underlying": cl.root, "expiry": cl.expiry.isoformat(),
                              "right": "call" if cl.right == "C" else "put",
                              "long_strike": cl.strike, "short_strike": cs.strike})
            net[key] = net.get(key, 0) + (int(round(q[0])) if all(opens) else -int(round(q[0])))
        bad = sorted(k for k, v in net.items() if v < 0)
        if bad:
            raise NetShortError(f"{bad[0]}: closes exceed opens (net below zero); the reading window may cut the open")
        return {k: v for k, v in net.items() if v > 0}

    def cancel_stale(self, max_age_minutes, now=None):
        """Cancel open orders older than the age. Bypasses governor and stop flag (risk-reducing)."""
        now = now or datetime.now(timezone.utc)
        out = FollowUp()
        for coid, e in self._open_orders().items():
            if self._age_min(e["ts"], now) <= max_age_minutes:
                out.still_open.append(coid)
                continue
            try:
                oid = e["order_id"] or str(self._client.get_order_by_client_id(coid).id)
            except Exception as ex:
                out.errors.append((coid, type(ex).__name__))
                continue
            self._ledger.append("note", {"msg": "cancel_requested", "order_id": oid,
                                         "client_order_id": coid, "broker": self._broker})
            try:
                self._client.cancel_order_by_id(oid)
                result = "cancel accepted"
            except Exception as ex:
                result = f"cancel failed: {type(ex).__name__}"
                out.errors.append((coid, type(ex).__name__))
            self._ledger.append("note", {"msg": "cancel_result", "result": result, "order_id": oid,
                                         "client_order_id": coid, "broker": self._broker})
            try:   # record any partial fill and the final status
                self._refresh_one(coid, e)
                out.updated.append(coid)
            except Exception as ex:
                out.errors.append((coid, type(ex).__name__))
        return out
