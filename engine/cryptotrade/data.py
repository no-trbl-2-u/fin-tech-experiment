"""Crypto market data for the crypto day-trading pot (spec 37, chunk 37.6), read-only.

latest_quote(symbol), latest_trade(symbol) and bars(symbol, start, end, timeframe) go through alpaca-py's
CryptoHistoricalDataClient. Crypto market data needs no key, so none is read, stored or printed here; the client is
built with no arguments, on feed "us" (Alpaca's own venue). Pass `client=` to use another (the tests' fake).

  latest_quote -> {"symbol", "bid", "ask", "bid_size", "ask_size", "time"}   prices and sizes Decimal, time aware UTC
  latest_trade -> {"symbol", "price", "size", "time"}
  bars         -> [{"time", "open", "high", "low", "close", "volume"}] oldest first, Decimal, time aware UTC
  timeframe is "<n>Min" (1 to 59), "<n>Hour" (1 to 23) or "1Day", e.g. "5Min"; anything else is refused.

DataError names what is missing; a client's own exception propagates (callers name its type only).
"""
import re
from datetime import timezone
from decimal import Decimal

FEED = "us"
_TIMEFRAME = re.compile(r"^(\d{1,3})(Min|Hour|Day)$")
_LIMITS = {"Min": 59, "Hour": 23, "Day": 1}


class DataError(Exception):
    """The data answered with something unusable."""


def default_client():  # pragma: no cover - needs alpaca-py
    from alpaca.data.historical.crypto import CryptoHistoricalDataClient
    return CryptoHistoricalDataClient()      # no keys: crypto market data is public


def _feed():
    """The feed as alpaca-py's CryptoFeed enum: alpaca-py builds the path from `feed.value`, so the plain string
    raises AttributeError. CryptoFeed is a str enum, so it still equals "us". Falls back to the string only when
    alpaca-py is not installed (a fake client then reads it)."""
    try:
        from alpaca.data.enums import CryptoFeed
    except Exception:  # pragma: no cover - alpaca-py missing
        return FEED
    return CryptoFeed(FEED)


def _dec(x, what):
    if x is None or isinstance(x, bool):
        raise DataError(f"{what} is missing")
    try:
        d = Decimal(str(x))
    except Exception:
        raise DataError(f"{what} is not a number")
    if not d.is_finite():
        raise DataError(f"{what} is not finite")
    return d


def _utc(t, what):
    if t is None or getattr(t, "tzinfo", None) is None:
        raise DataError(f"{what} has no time zone")
    return t.astimezone(timezone.utc)


def _pick(res, symbol):
    """The one record for `symbol` from a dict answer (alpaca-py keys by symbol)."""
    try:
        v = res[symbol]
    except (KeyError, TypeError):
        raise DataError(f"no data for {symbol}")
    if v is None:
        raise DataError(f"no data for {symbol}")
    return v


def _get(o, *names):
    for n in names:
        v = o.get(n) if isinstance(o, dict) else getattr(o, n, None)
        if v is not None:
            return v
    return None


def latest_quote(symbol, client=None):
    c = client or default_client()
    res = c.get_crypto_latest_quote(_request("CryptoLatestQuoteRequest", symbol), feed=_feed())
    q = _pick(res, symbol)
    return {"symbol": symbol, "bid": _dec(_get(q, "bid_price", "bid"), "bid"),
            "ask": _dec(_get(q, "ask_price", "ask"), "ask"),
            "bid_size": _dec(_get(q, "bid_size") or 0, "bid_size"), "ask_size": _dec(_get(q, "ask_size") or 0, "ask_size"),
            "time": _utc(_get(q, "timestamp", "time"), "quote time")}


def latest_trade(symbol, client=None):
    c = client or default_client()
    res = c.get_crypto_latest_trade(_request("CryptoLatestTradeRequest", symbol), feed=_feed())
    t = _pick(res, symbol)
    return {"symbol": symbol, "price": _dec(_get(t, "price", "p"), "price"), "size": _dec(_get(t, "size", "s") or 0, "size"),
            "time": _utc(_get(t, "timestamp", "time"), "trade time")}


def bars(symbol, start, end, timeframe="5Min", client=None):
    c = client or default_client()
    m = _TIMEFRAME.match(timeframe) if isinstance(timeframe, str) else None
    if not m or not 1 <= int(m.group(1)) <= _LIMITS[m.group(2)]:
        raise DataError(f"timeframe must look like 1Min, 5Min, 15Min, 1Hour or 1Day, got {timeframe!r}")
    req = _request("CryptoBarsRequest", symbol, start=start, end=end, timeframe=timeframe)
    res = c.get_crypto_bars(req, feed=_feed())
    data = getattr(res, "data", res)
    rows = _pick(data, symbol)
    return [{"time": _utc(_get(b, "timestamp", "time"), "bar time"),
             **{k: _dec(_get(b, k), k) for k in ("open", "high", "low", "close", "volume")}} for b in rows]


def _request(kind, symbol, **kw):
    """The alpaca-py request object (lazy import). With a fake client, tests set `request_factory` instead."""
    if request_factory is not None:
        return request_factory(kind, symbol, **kw)
    from alpaca.data import requests as r  # pragma: no cover - needs alpaca-py
    if kind == "CryptoBarsRequest":  # pragma: no cover
        from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
        n, unit = _TIMEFRAME.match(kw["timeframe"]).groups()
        kw["timeframe"] = TimeFrame(int(n), {"Min": TimeFrameUnit.Minute, "Hour": TimeFrameUnit.Hour,
                                             "Day": TimeFrameUnit.Day}[unit])
    return getattr(r, kind)(symbol_or_symbols=symbol, **kw)  # pragma: no cover


request_factory = None     # tests inject: (kind, symbol, **kw) -> a plain request stand-in


# ---- the session's scan (chunk 37.8): pure ranking of coins by the last hour's 5-minute bars ----------------------

def summarize_bars(rows):
    """{"bars", "dollar_volume", "pct_move", "last_close", "last_bar_time"} for one coin's bars (oldest first, as
    bars() returns), or None when there are none. Dollar volume is the sum of close x volume; the move is the last
    close against the first open, in percent."""
    if not rows:
        return None
    first_open, last_close = rows[0]["open"], rows[-1]["close"]
    if first_open <= 0:
        return None
    return {"bars": len(rows), "dollar_volume": sum((r["close"] * r["volume"] for r in rows), Decimal(0)),
            "pct_move": (last_close - first_open) / first_open * 100, "last_close": last_close,
            "last_bar_time": rows[-1]["time"]}


def rank_coins(summaries, top):
    """The `top` summaries (a list of dicts with a "symbol") by dollar volume, largest first; ties by symbol."""
    return sorted(summaries, key=lambda s: (-s["dollar_volume"], s["symbol"]))[:max(0, top)]


def news_client(env):  # pragma: no cover - needs alpaca-py and keys
    """(client, None), or (None, why) when this alpaca-py has no news client or there is no key pair in env."""
    try:
        from alpaca.data.historical.news import NewsClient
    except Exception:
        return None, "the installed alpaca-py has no news client"
    from engine import envkeys
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        return None, "no Alpaca key pair in the environment (news needs one; market data does not)"
    return NewsClient(key, secret), None
