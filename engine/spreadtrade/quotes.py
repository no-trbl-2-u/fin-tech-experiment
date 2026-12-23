"""Two-leg option quotes, open interest, the floor and the mark (spec 43, chunk 43.6, A6). Read-only.

Prices are Decimal dollars a share. Every threshold comes from a SpreadConfig; no limit number lives here.
The readers take an injected client (alpaca-py's OptionHistoricalDataClient, TradingClient, StockHistoricalDataClient,
or a fake with the same methods) and never place or change an order.

  read_leg_quotes(data_client, symbols, now) -> {symbol: LegQuote}   one request, feed "indicative" (the free feed)
  read_open_interest(trading_client, symbol) -> (open_interest, as_of_date)   from the contract record
  read_daily_bars(stock_client, underlying, now) -> [{"close", "volume"}]   oldest first, for stock_floor_reasons
  net_quote(long, short, width, kind) -> NetQuote(net_mid, natural, mark, ...)
  mark(value, width) -> value kept between 0 and width
  leg_reasons / net_reasons / stock_floor_reasons -> lists of refusal codes (empty when clear)
  marks_units(cfg, units, quotes, now, previous) -> the `units` map of a `marks` note

kind is "debit" (value = long mid - short mid, what the unit is worth) or "credit" (value = short mid - long mid,
what it costs to buy back). `long` is the bought leg and `short` the sold leg in both kinds (the unit key's bought and
sold strikes), so the caller needs no sign convention.
"""
import statistics
from dataclasses import dataclass
from datetime import timezone
from decimal import Decimal

FEED = "indicative"
HISTORY = 20                 # daily bars the stock floor reads (spec 43 item 9: 20-day median)
BARS_LOOKBACK_DAYS = 45      # calendar days asked for, to hold 20 sessions across holidays
BARS_DELAY_MIN = 16          # the free plan serves SIP bars only when `end` is at least 15 minutes old (docs/ACCOUNT-FACTS.md)
KINDS = ("debit", "credit")

QUOTE_MISSING, QUOTE_STALE, QUOTE_CROSSED = "quote_missing", "quote_stale", "quote_crossed"
LEG_TOO_WIDE, OPEN_INTEREST_LOW = "leg_too_wide", "open_interest_low"
NET_OUT_OF_BOUNDS, PRICE_MOVED = "net_out_of_bounds", "price_moved"
STOCK_PRICE_LOW, STOCK_VOLUME_LOW, BARS_SHORT = "stock_price_low", "stock_volume_low", "bars_short"


class QuoteError(Exception):
    """The data answered with something unusable."""


@dataclass(frozen=True)
class LegQuote:
    symbol: str
    bid: Decimal
    ask: Decimal
    mid: Decimal
    at: object          # aware UTC datetime of the quote
    age_s: float        # seconds from `at` to the `now` the reader was given


@dataclass(frozen=True)
class NetQuote:
    kind: str
    net_mid: Decimal    # the unit's value a share at the mids, unclamped
    natural: Decimal    # what crossing both legs' quotes costs (debit: pay; credit: pay to buy back)
    mark: Decimal       # net_mid kept between 0 and width
    width: Decimal


def _dec(x):
    if x is None or isinstance(x, bool):
        return None
    try:
        d = Decimal(str(x))
    except Exception:
        return None
    return d if d.is_finite() else None


def _get(o, *names):
    for n in names:
        v = o.get(n) if isinstance(o, dict) else getattr(o, n, None)
        if v is not None:
            return v
    return None


def _utc(t):
    if t is None or getattr(t, "tzinfo", None) is None:
        return None
    return t.astimezone(timezone.utc)


def _options_feed():
    """alpaca-py builds the request from the OptionsFeed enum; a str enum, so it still equals "indicative"."""
    try:
        from alpaca.data.enums import OptionsFeed
    except Exception:  # pragma: no cover - alpaca-py missing
        return FEED
    return OptionsFeed(FEED)


def default_data_client(key, secret):  # pragma: no cover - needs alpaca-py and keys from the caller
    from alpaca.data.historical.option import OptionHistoricalDataClient
    return OptionHistoricalDataClient(key, secret)


def leg_quote(symbol, raw, now):
    """A LegQuote from one raw quote (object or dict with bid_price, ask_price, timestamp), or None when it is
    unusable (a missing field, a non-number, no time zone). A crossed quote is still returned: leg_reasons names it."""
    if raw is None:
        return None
    bid, ask = _dec(_get(raw, "bid_price", "bid")), _dec(_get(raw, "ask_price", "ask"))
    at = _utc(_get(raw, "timestamp", "time"))
    if bid is None or ask is None or at is None:
        return None
    return LegQuote(symbol, bid, ask, (bid + ask) / 2, at, (now.astimezone(timezone.utc) - at).total_seconds())


def read_leg_quotes(data_client, symbols, now):
    """{symbol: LegQuote} for the symbols that answered usably, from one latest-quote request on the indicative feed.
    A symbol the feed does not return, or returns unusably, is left out (leg_reasons then says quote_missing)."""
    from alpaca.data.requests import OptionLatestQuoteRequest
    symbols = list(symbols)
    res = data_client.get_option_latest_quote(OptionLatestQuoteRequest(symbol_or_symbols=symbols, feed=_options_feed()))
    out = {}
    for s in symbols:
        try:
            q = leg_quote(s, res[s], now)
        except (KeyError, TypeError):
            q = None
        if q is not None:
            out[s] = q
    return out


def read_open_interest(trading_client, symbol):
    """(open_interest int or None, as_of date or None) from the contract record (alpaca-py get_option_contract)."""
    c = trading_client.get_option_contract(symbol)
    oi = _get(c, "open_interest")
    try:
        oi = int(oi) if oi is not None else None
    except (TypeError, ValueError):
        oi = None
    return oi, _get(c, "open_interest_date")


def read_daily_bars(stock_client, underlying, now):
    """[{"close", "volume"}] oldest first: the last daily bars of `underlying` (a StockHistoricalDataClient).
    The whole market's bars (SIP), up to BARS_DELAY_MIN minutes ago: the floor is a stock's whole dollar volume, and
    IEX alone is a few percent of it (AMZN: about 0.4 of 10 billion dollars a day)."""
    from datetime import timedelta
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    req = StockBarsRequest(symbol_or_symbols=underlying, timeframe=TimeFrame.Day,
                           start=now - timedelta(days=BARS_LOOKBACK_DAYS),
                           end=now - timedelta(minutes=BARS_DELAY_MIN), feed=DataFeed.SIP)
    res = stock_client.get_stock_bars(req)
    try:
        bars = res[underlying]
    except (KeyError, TypeError):
        raise QuoteError(f"no bars for {underlying}")
    return [{"close": _get(b, "close"), "volume": _get(b, "volume")} for b in bars]


def mark(value, width):
    """`value` kept between 0 and `width` (the feed has read $100 for a $1-wide spread)."""
    v, w = _dec(value), _dec(width)
    return max(Decimal(0), min(v, w))


def net_quote(long, short, width, kind):
    """The unit's net quote from its two LegQuotes. `long` is the leg the unit buys, `short` the leg it sells.

    debit:  net_mid = long.mid - short.mid; natural = long.ask - short.bid (buy the long at its ask, sell the short
            at its bid).
    credit: net_mid = short.mid - long.mid, the value to buy the unit back; natural = short.ask - long.bid (buy the
            sold leg back at its ask, sell the bought leg at its bid).
    The caller passes the bought leg as `long` and the sold leg as `short` in both kinds; the sign is handled here."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    w = _dec(width)
    if kind == "debit":
        net_mid, natural = long.mid - short.mid, long.ask - short.bid
    else:
        net_mid, natural = short.mid - long.mid, short.ask - long.bid
    return NetQuote(kind, net_mid, natural, mark(net_mid, w), w)


def leg_reasons(cfg, quote, open_interest, now):
    """Refusal codes for one leg: quote_missing, quote_stale, quote_crossed, leg_too_wide, open_interest_low."""
    if quote is None:
        return [QUOTE_MISSING] if open_interest is not None and open_interest >= cfg.min_open_interest \
            else [QUOTE_MISSING, OPEN_INTEREST_LOW]
    out = []
    age = (now.astimezone(timezone.utc) - quote.at).total_seconds()
    if age > cfg.max_quote_age_s:
        out.append(QUOTE_STALE)
    if quote.bid > quote.ask or quote.bid < 0 or quote.ask <= 0:
        out.append(QUOTE_CROSSED)
    else:
        allowed = max(Decimal(str(cfg.max_leg_width_frac)) * quote.mid, Decimal(str(cfg.max_leg_width_usd)))
        if quote.ask - quote.bid > allowed:
            out.append(LEG_TOO_WIDE)
    if open_interest is None or open_interest < cfg.min_open_interest:
        out.append(OPEN_INTEREST_LOW)
    return out


def net_reasons(cfg, kind, limit_net, long, short, width):
    """net_out_of_bounds (net mid not strictly inside 0 and width) and price_moved (debit: net mid above limit_net by
    more than max_price_move_frac x width; credit: net mid below limit_net by more than that)."""
    nq = net_quote(long, short, width, kind)
    out = []
    if not (0 < nq.net_mid < nq.width):
        out.append(NET_OUT_OF_BOUNDS)
    room = Decimal(str(cfg.max_price_move_frac)) * nq.width
    limit = _dec(limit_net)
    if kind == "debit" and nq.net_mid - limit > room:
        out.append(PRICE_MOVED)
    elif kind == "credit" and limit - nq.net_mid > room:
        out.append(PRICE_MOVED)
    return out


def stock_floor_reasons(cfg, underlying, daily_bars):
    """[] for an ETF in cfg.etfs. Else stock_price_low (last close under min_stock_price), stock_volume_low (20-day
    median of close x volume under min_stock_dollar_volume), or bars_short alone when fewer than 20 bars."""
    if underlying in cfg.etfs:
        return []
    bars = list(daily_bars or [])
    if len(bars) < HISTORY:
        return [BARS_SHORT]
    last = bars[-HISTORY:]
    closes = [_dec(_get(b, "close")) for b in last]
    vols = [_dec(_get(b, "volume")) for b in last]
    if any(c is None for c in closes) or any(v is None for v in vols):
        return [BARS_SHORT]
    out = []
    if closes[-1] < Decimal(str(cfg.min_stock_price)):
        out.append(STOCK_PRICE_LOW)
    if statistics.median(c * v for c, v in zip(closes, vols)) < Decimal(str(cfg.min_stock_dollar_volume)):
        out.append(STOCK_VOLUME_LOW)
    return out


def marks_units(cfg, units, quotes, now, previous=None):
    """The `units` map of a `marks` note: unit key -> {value, long_mid, short_mid, basis}.

    `units` is {unit_key: (kind, long_symbol, short_symbol, width)} with long_symbol the bought leg; `quotes` is
    read_leg_quotes' answer; `previous` is the last marks' `units` map. A unit whose two legs both have a quote that
    is present, uncrossed and no older than cfg.max_quote_age_s gets basis "quote" and its mark (between 0 and the
    width) as value. Any other unit keeps its previous entry with basis "stale"; with no previous entry it has value
    None and basis "stale". Values and mids are floats, ready for the ledger."""
    previous = previous or {}
    out = {}
    for key, (kind, long_sym, short_sym, width) in units.items():
        lq, sq = quotes.get(long_sym), quotes.get(short_sym)
        fresh = all(q is not None and not {QUOTE_STALE, QUOTE_CROSSED} & set(leg_reasons(cfg, q, cfg.min_open_interest, now))
                    for q in (lq, sq))
        if fresh:
            nq = net_quote(lq, sq, width, kind)
            out[key] = {"value": float(nq.mark), "long_mid": float(lq.mid), "short_mid": float(sq.mid),
                        "basis": "quote"}
        else:
            old = previous.get(key) or {}
            out[key] = {"value": old.get("value"), "long_mid": old.get("long_mid"),
                        "short_mid": old.get("short_mid"), "basis": "stale"}
    return out
