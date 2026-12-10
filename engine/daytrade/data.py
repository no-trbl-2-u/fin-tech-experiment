"""The day-trading session's data commands (spec 35, chunk 35.6, A9). Read-only: no order of any kind.

Each public function takes a Context (injected clients, so tests need no network) and returns one plain dict that
scripts/daytrade_data.py prints as JSON: clock, scan, bars, quote, news, filings. Every result carries `fetched_at`
(UTC, ISO); every price result carries `feed: "iex"`. Times of market events are New York wall-clock with offset.

Sources, and only these hosts:
- Alpaca market data (data.alpaca.markets): stock bars, snapshots, latest quote and trade, news. Every price request
  passes feed=DataFeed.IEX explicitly; there is no way to ask for another feed.
- Alpaca trading API, paper endpoint (paper-api.alpaca.markets): the clock, the calendar and the asset list only.
- SEC (www.sec.gov for the ticker map, data.sec.gov for submissions), with a User-Agent that names the requester.
No other host is asked: sec_http refuses any other URL before a request is made.

Rules:
- Keys come from engine.envkeys through the environment; they are never stored, logged or put in a message. A client
  exception is reported by its type name only (the caller does that; this module's own DataError messages are
  written here and hold no request detail).
- alpaca-py is imported lazily. Nothing here imports an order path, the past-data intraday work, or reads a
  sealed or forward data folder. The only files written are the disk caches under data/daytrade/.
- Scan floors are named constants here (config/daytrade.yaml has no such keys): D?daytrade-scan-floors.
- IEX volume is a small share of the market's, so the dollar-volume floor and the relative volume are on IEX volume.
"""
import json
import math
import re
import statistics
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from engine import envkeys

ROOT = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = ROOT / "data" / "daytrade"
NY = ZoneInfo("America/New_York")
UTC = timezone.utc
FEED = "iex"

MIN_PRIOR_CLOSE = 5.0                        # same floors as the past-data scan (D115), here on IEX daily bars
MIN_MEDIAN_DOLLAR_VOLUME = 1_000_000.0       # median of close x IEX volume over the last 20 sessions
HISTORY = 20
DAILY_LOOKBACK_DAYS = 45                     # calendar days asked for, to hold 20 sessions across holidays
DAILY_BATCH = 200                            # symbols per daily-bars request (200 x ~30 bars < one 10,000-row page)
SNAPSHOT_BATCH = 100                         # symbols per snapshot request
MIN_ELAPSED_MINUTES = 5                      # relative volume is not computed on a thinner slice of the session
EXCHANGES = ("NYSE", "NASDAQ", "AMEX")
SYMBOL = re.compile(r"[A-Z]{1,5}")
NOT_COMMON = re.compile(r"\b(ETF|ETN|ETP|Funds?|Warrants?|Rights?|Units?|Notes?|Preferred|Depositary|Debentures?)\b",
                        re.IGNORECASE)
TIMEFRAMES = {"1Min": 1, "5Min": 5}
MAX_BARS, MAX_DAYS = 2000, 10
QUOTE_STALE_SECONDS = 60
NEWS_LIMIT, MAX_NEWS_HOURS = 50, 24 * 30
FILINGS_LIMIT, MAX_FILING_DAYS = 100, 365
SEC_MIN_INTERVAL = 0.25                      # seconds between SEC requests: at most 4 a second (SEC allows 10)
SEC_HOSTS = ("www.sec.gov", "data.sec.gov")
SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
VOLUME_NOTE = ("IEX volume is a small share of the whole market's volume. The dollar-volume floor and the relative "
               "volume here are computed on IEX volume, so they are not comparable with consolidated figures.")
RELVOL_METHOD = ("relative_volume = volume so far today / (average IEX daily volume of the last 20 sessions x the "
                 "fraction of the session elapsed). It assumes volume is spread evenly over the session, so it "
                 "reads high near the open, when volume is heaviest.")


class DataError(ValueError):
    """A request this module refuses, or data it will not return. The message is ours, never a client's text."""


def _utcnow():
    return datetime.now(UTC)


def stamp(ts):
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def ny_iso(ts):
    if not isinstance(ts, datetime):
        raise DataError("a time from the feed is not a datetime")
    if ts.tzinfo is None:
        raise DataError("a time from the feed has no timezone")
    return ts.astimezone(NY).isoformat(timespec="seconds")


def ny_date(ts):
    return ts.astimezone(NY).date()


@dataclass
class Context:
    stock: object                      # alpaca StockHistoricalDataClient (or a fake)
    news: object                       # alpaca NewsClient (or a fake)
    trading: object                    # alpaca TradingClient, paper (or a fake): clock, calendar, assets only
    http: object                       # callable url -> parsed JSON, SEC hosts only (see sec_http)
    now: object = lambda: _utcnow()    # callable -> aware datetime
    cache_dir: Path = None
    sleep: object = lambda s: time.sleep(s)
    monotonic: object = lambda: time.monotonic()
    counts: dict = field(default_factory=dict)
    _last_sec: float = None

    def __post_init__(self):
        if self.cache_dir is None:
            self.cache_dir = CACHE_DIR

    def call(self, kind, fn, *args):
        """One counted client request."""
        self.counts[kind] = self.counts.get(kind, 0) + 1
        return fn(*args)

    def sec_get(self, url):
        """One SEC request, spaced at least SEC_MIN_INTERVAL after the last."""
        if self._last_sec is not None:
            wait = SEC_MIN_INTERVAL - (self.monotonic() - self._last_sec)
            if wait > 0:
                self.sleep(wait)
        self._last_sec = self.monotonic()
        return self.http(url)


# ---- real clients (alpaca-py is imported only here and in the request builders) ------------------------------------

def sec_http(user_agent):
    """A url -> JSON callable for SEC hosts only. Refuses any other host, scheme or redirect before it asks."""
    ua = (user_agent or "").strip()
    if not ua or "\n" in ua or "\r" in ua:
        raise DataError("SEC_USER_AGENT is not set: SEC requires a User-Agent that names who is asking")

    def get(url):
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in SEC_HOSTS:
            raise DataError("refused: only https requests to www.sec.gov and data.sec.gov are made for filings")
        import requests
        r = requests.get(url, headers={"User-Agent": ua, "Accept": "application/json"}, timeout=20,
                         allow_redirects=False)
        if r.status_code != 200:
            raise DataError(f"SEC answered HTTP {r.status_code}")
        return r.json()
    return get


def build_context(env, user_agent=None, cache_dir=None):  # pragma: no cover - needs alpaca-py and keys
    key, secret = envkeys.resolve(env)
    if not key:
        raise DataError("Alpaca keys: " + envkeys.MISSING)
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.historical.news import NewsClient
    from alpaca.trading.client import TradingClient
    http = sec_http(user_agent) if user_agent else _no_sec
    return Context(stock=StockHistoricalDataClient(key, secret), news=NewsClient(key, secret),
                   trading=TradingClient(key, secret, paper=True), http=http, now=lambda: _utcnow(),
                   cache_dir=cache_dir or CACHE_DIR)


def _no_sec(url):
    raise DataError("SEC_USER_AGENT is not set: SEC requires a User-Agent that names who is asking")


# ---- small helpers ------------------------------------------------------------------------------------------------

def _symbol(s):
    if not isinstance(s, str) or not SYMBOL.fullmatch(s):
        raise DataError("symbol must be 1 to 5 capital letters")
    return s


def _int_between(x, name, lo, hi):
    if isinstance(x, bool) or not isinstance(x, int) or not lo <= x <= hi:
        raise DataError(f"{name} must be a whole number from {lo} to {hi}")
    return x


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _val(x):
    return getattr(x, "value", x)


def _read_cache(path, today):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and d.get("date") == today.isoformat() else None


def _write_cache(path, obj, today, prefix):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    for old in path.parent.glob(prefix + "*.json"):        # one file a kind: the older days' caches go
        if old != path:
            old.unlink(missing_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"date": today.isoformat(), **obj}), encoding="utf-8")
    tmp.replace(path)


# ---- clock ----------------------------------------------------------------------------------------------------------

def _session_of(cal, day):
    for c in cal:
        if c.date == day:
            return c
    return None


def clock(ctx):
    """Is the market open now; today's open and close in New York time (an early close shows as 13:00)."""
    from alpaca.trading.requests import GetCalendarRequest
    now = ctx.now()
    today = ny_date(now)
    ck = ctx.call("clock", ctx.trading.get_clock)
    cal = ctx.call("calendar", ctx.trading.get_calendar, GetCalendarRequest(start=today, end=today))
    s = _session_of(cal, today)
    close = s.close.strftime("%H:%M") if s else None
    return {"fetched_at": stamp(now), "is_open": bool(ck.is_open), "now_ny": ny_iso(ck.timestamp),
            "date": today.isoformat(), "market_day": s is not None,
            "open": s.open.strftime("%H:%M") if s else None, "close": close,
            "early_close": bool(s and close != "16:00"),
            "next_open_ny": ny_iso(ck.next_open), "next_close_ny": ny_iso(ck.next_close)}


# ---- bars -----------------------------------------------------------------------------------------------------------

def _validate_bars(rows):
    last = None
    for b in rows:
        if not isinstance(b.timestamp, datetime) or b.timestamp.tzinfo is None:
            raise DataError("bar validation: a bar time has no timezone")
        if last is not None and b.timestamp <= last:
            raise DataError("bar validation: bar times are not strictly ascending (duplicate or out of order)")
        last = b.timestamp
        if not all(_finite(x) for x in (b.open, b.high, b.low, b.close, b.volume)):
            raise DataError("bar validation: a price or volume is not a finite number")
        if min(b.open, b.high, b.low, b.close) <= 0:
            raise DataError("bar validation: a price is not positive")
        if b.high < b.low:
            raise DataError("bar validation: a bar's high is below its low")
        if b.volume < 0:
            raise DataError("bar validation: a volume is negative")


def bars(ctx, symbol, timeframe, limit=30, days=1):
    """The latest `limit` completed regular-session bars over the last `days` sessions, New York times."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    from alpaca.trading.requests import GetCalendarRequest
    _symbol(symbol)
    if timeframe not in TIMEFRAMES:
        raise DataError(f"timeframe must be one of {sorted(TIMEFRAMES)}")
    _int_between(limit, "limit", 1, MAX_BARS)
    _int_between(days, "days", 1, MAX_DAYS)
    minutes = TIMEFRAMES[timeframe]
    now = ctx.now()
    today = ny_date(now)
    cal = ctx.call("calendar", ctx.trading.get_calendar,
                   GetCalendarRequest(start=today - timedelta(days=days * 2 + 10), end=today))
    sessions = sorted((c for c in cal if c.date <= today), key=lambda c: c.date)[-days:]
    base = {"fetched_at": stamp(now), "feed": FEED, "symbol": symbol, "timeframe": timeframe, "session": "regular",
            "days": days, "limit": limit}
    if not sessions:
        return {**base, "bars": [], "count": 0, "incomplete_bar_dropped": False,
                "note": "No trading session in the window, so there are no bars."}
    spans = {c.date: (c.open.replace(tzinfo=NY), c.close.replace(tzinfo=NY)) for c in sessions}
    req = StockBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame(minutes, TimeFrameUnit.Minute),
                           start=min(o for o, _ in spans.values()).astimezone(UTC), end=now,
                           feed=DataFeed.IEX)
    res = ctx.call("bars", ctx.stock.get_stock_bars, req)
    raw = (res.data if hasattr(res, "data") else res).get(symbol, [])
    rows = []
    for b in raw:
        span = spans.get(ny_date(b.timestamp)) if isinstance(b.timestamp, datetime) and b.timestamp.tzinfo else None
        if span and span[0] <= b.timestamp.astimezone(NY) < span[1]:
            rows.append(b)
    _validate_bars(rows)
    step = timedelta(minutes=minutes)
    complete = [b for b in rows if b.timestamp + step <= now]
    dropped = len(rows) - len(complete)
    out = [{"time": ny_iso(b.timestamp), "open": b.open, "high": b.high, "low": b.low, "close": b.close,
            "volume": b.volume} for b in complete[-limit:]]
    note = ("Completed bars only, regular session only (09:30 to the close, New York time). The bar still forming "
            "was left out (incomplete bar dropped)." if dropped else
            "Completed bars only, regular session only (09:30 to the close, New York time). No incomplete bar was "
            "returned.")
    return {**base, "bars": out, "count": len(out), "incomplete_bar_dropped": dropped > 0, "note": note}


# ---- quote ----------------------------------------------------------------------------------------------------------

def quote(ctx, symbol):
    """Latest bid, ask, sizes and last trade with their times; the spread; a flag when the quote is over 60 s old."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockLatestQuoteRequest, StockLatestTradeRequest
    _symbol(symbol)
    now = ctx.now()
    q = ctx.call("quote", ctx.stock.get_stock_latest_quote,
                 StockLatestQuoteRequest(symbol_or_symbols=symbol, feed=DataFeed.IEX)).get(symbol)
    if q is None:
        raise DataError(f"no quote was returned for {symbol}")
    t = ctx.call("trade", ctx.stock.get_stock_latest_trade,
                 StockLatestTradeRequest(symbol_or_symbols=symbol, feed=DataFeed.IEX)).get(symbol)
    bid, ask = q.bid_price, q.ask_price
    age = (now - q.timestamp).total_seconds()
    spread_cents = spread_bps = None
    crossed = False
    note = None
    if not (_finite(bid) and _finite(ask)) or bid <= 0 or ask <= 0:
        note = "no usable bid or ask: the spread is not computed"
    elif ask < bid:
        crossed = True
        note = "the book is crossed (ask below bid): the spread is not computed"
    else:
        spread_cents = round((ask - bid) * 100, 4)
        spread_bps = round((ask - bid) / ((ask + bid) / 2) * 10_000, 2)
    return {"fetched_at": stamp(now), "feed": FEED, "symbol": symbol, "bid": bid, "bid_size": q.bid_size,
            "ask": ask, "ask_size": q.ask_size, "quote_time": ny_iso(q.timestamp), "quote_age_seconds": age,
            "stale": age > QUOTE_STALE_SECONDS, "stale_after_seconds": QUOTE_STALE_SECONDS,
            "spread_cents": spread_cents, "spread_bps": spread_bps, "crossed": crossed,
            "last_trade": None if t is None else {"price": t.price, "size": t.size, "time": ny_iso(t.timestamp)},
            "note": note}


# ---- news -----------------------------------------------------------------------------------------------------------

def news(ctx, symbol, hours=24):
    """Alpaca news headlines for a symbol from the last `hours`. Headline, summary and link only: no article body."""
    from alpaca.data.requests import NewsRequest
    _symbol(symbol)
    _int_between(hours, "hours", 1, MAX_NEWS_HOURS)
    now = ctx.now()
    req = NewsRequest(symbols=symbol, start=now - timedelta(hours=hours), end=now, limit=NEWS_LIMIT, sort="desc",
                      include_content=False)
    res = ctx.call("news", ctx.news.get_news, req)
    items = (res.data if hasattr(res, "data") else res).get("news", [])
    items = sorted(items, key=lambda a: a.created_at, reverse=True)
    return {"fetched_at": stamp(now), "source": "alpaca", "symbol": symbol, "hours": hours,
            "articles": [{"id": a.id, "time": ny_iso(a.created_at), "headline": a.headline, "summary": a.summary,
                          "source": a.source, "symbols": list(a.symbols or []), "url": a.url} for a in items],
            "count": len(items)}


# ---- filings --------------------------------------------------------------------------------------------------------

def _cik(ctx, symbol, today):
    path = Path(ctx.cache_dir) / "sec_tickers.json"
    cached = _read_cache(path, today)
    if cached is None:
        raw = ctx.sec_get(SEC_TICKERS_URL)
        mapping = {str(v["ticker"]).upper(): int(v["cik_str"]) for v in raw.values()}
        cached = {"map": mapping}
        _write_cache(path, cached, today, "sec_tickers")
    cik = cached["map"].get(symbol)
    if cik is None:
        raise DataError(f"{symbol} is not in SEC's ticker list")
    return cik


def filings(ctx, symbol, days=14):
    """Recent SEC filings of a ticker: form, date, accession number, primary document URL, 8-K items."""
    _symbol(symbol)
    _int_between(days, "days", 1, MAX_FILING_DAYS)
    now = ctx.now()
    today = ny_date(now)
    cik = _cik(ctx, symbol, today)
    sub = ctx.sec_get(SEC_SUBMISSIONS_URL.format(cik=f"{cik:010d}"))
    rec = sub["filings"]["recent"]
    since = today - timedelta(days=days)
    out = []
    for i, acc in enumerate(rec["accessionNumber"]):
        fdate = rec["filingDate"][i]
        if date.fromisoformat(fdate) < since:
            continue
        doc = rec["primaryDocument"][i] if i < len(rec.get("primaryDocument", [])) else ""
        items = rec["items"][i] if i < len(rec.get("items", [])) else ""
        accepted = None
        try:
            accepted = ny_iso(datetime.fromisoformat(rec["acceptanceDateTime"][i].replace("Z", "+00:00")))
        except (KeyError, IndexError, ValueError):
            pass
        out.append({"form": rec["form"][i], "filing_date": fdate, "accepted": accepted, "accession_number": acc,
                    "url": (f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"
                            if doc else None),
                    "items": [x.strip() for x in items.split(",") if x.strip()] or None})
    out = out[:FILINGS_LIMIT]
    return {"fetched_at": stamp(now), "source": "sec", "symbol": symbol, "cik": f"{cik:010d}", "days": days,
            "filings": out, "count": len(out)}


# ---- scan -----------------------------------------------------------------------------------------------------------

def _is_common_stock(a):
    return (bool(a.tradable) and _val(a.status) == "active" and _val(a.exchange) in EXCHANGES
            and bool(SYMBOL.fullmatch(a.symbol or "")) and not NOT_COMMON.search(a.name or ""))


def _universe(ctx, today):
    from alpaca.trading.enums import AssetClass, AssetStatus
    from alpaca.trading.requests import GetAssetsRequest
    path = Path(ctx.cache_dir) / f"universe-{today.isoformat()}.json"
    cached = _read_cache(path, today)
    if cached is not None:
        return cached["symbols"], "hit"
    assets = ctx.call("assets", ctx.trading.get_all_assets,
                      GetAssetsRequest(status=AssetStatus.ACTIVE, asset_class=AssetClass.US_EQUITY))
    symbols = sorted({a.symbol for a in assets if _is_common_stock(a)})
    _write_cache(path, {"symbols": symbols}, today, "universe-")
    return symbols, "miss"


def _batches(items, n):
    return [items[i:i + n] for i in range(0, len(items), n)]


def _daily_stats(ctx, symbols, today):
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    path = Path(ctx.cache_dir) / f"daily-stats-{today.isoformat()}.json"
    cached = _read_cache(path, today)
    if cached is not None:
        return cached["stats"], cached["counts"], "hit"
    start = datetime.combine(today - timedelta(days=DAILY_LOOKBACK_DAYS), datetime.min.time(), tzinfo=NY)
    end = datetime.combine(today, datetime.min.time(), tzinfo=NY)         # before today's session: prior days only
    stats, with_history = {}, 0
    for batch in _batches(symbols, DAILY_BATCH):
        res = ctx.call("daily_bars", ctx.stock.get_stock_bars,
                       StockBarsRequest(symbol_or_symbols=batch, timeframe=TimeFrame.Day, start=start, end=end,
                                        feed=DataFeed.IEX))
        got = res.data if hasattr(res, "data") else res
        for sym in batch:
            rows = sorted((b for b in got.get(sym, []) if ny_date(b.timestamp) < today), key=lambda b: b.timestamp)
            rows = rows[-HISTORY:]
            if len(rows) < HISTORY or not all(_finite(b.close) and _finite(b.volume) and b.close > 0 for b in rows):
                continue
            with_history += 1
            close = rows[-1].close
            med = statistics.median(b.close * b.volume for b in rows)
            if close >= MIN_PRIOR_CLOSE and med >= MIN_MEDIAN_DOLLAR_VOLUME:
                stats[sym] = {"prior_close": close, "median_dollar_volume": med,
                              "avg_volume": statistics.fmean(b.volume for b in rows)}
    counts = {"universe": len(symbols), "with_20_sessions": with_history, "passed_floors": len(stats)}
    _write_cache(path, {"stats": stats, "counts": counts}, today, "daily-stats-")
    return stats, counts, "miss"


def scan(ctx, top=10):
    """Today's gap-up candidates on IEX, ranked by gap and relative volume. Needs a trading day."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockSnapshotRequest
    from alpaca.trading.requests import GetCalendarRequest
    _int_between(top, "top", 1, 100)
    now = ctx.now()
    today = ny_date(now)
    cal = ctx.call("calendar", ctx.trading.get_calendar, GetCalendarRequest(start=today, end=today))
    session = _session_of(cal, today)
    if session is None:
        raise DataError("the market has no session today: there is nothing to scan")
    opens, closes = session.open.replace(tzinfo=NY), session.close.replace(tzinfo=NY)
    symbols, u_cache = _universe(ctx, today)
    stats, counts, d_cache = _daily_stats(ctx, symbols, today)
    elapsed = (now - opens.astimezone(UTC)).total_seconds() / 60
    fraction = (min(now, closes.astimezone(UTC)) - opens.astimezone(UTC)).total_seconds() / (closes - opens).total_seconds()
    dropped = {"no_snapshot": 0, "no_trade_today": 0, "no_gap_up": 0}
    cands = []
    for batch in _batches(sorted(stats), SNAPSHOT_BATCH):
        snaps = ctx.call("snapshots", ctx.stock.get_stock_snapshot,
                         StockSnapshotRequest(symbol_or_symbols=batch, feed=DataFeed.IEX))
        for sym in batch:
            s = snaps.get(sym)
            trade = getattr(s, "latest_trade", None)
            if trade is None:
                dropped["no_snapshot"] += 1
                continue
            if ny_date(trade.timestamp) != today:
                dropped["no_trade_today"] += 1
                continue
            st = stats[sym]
            gap = (trade.price / st["prior_close"] - 1) * 100
            if not gap > 0:
                dropped["no_gap_up"] += 1
                continue
            db = getattr(s, "daily_bar", None)
            vol = db.volume if db is not None and ny_date(db.timestamp) == today and elapsed > 0 else 0
            rel = None
            if elapsed >= MIN_ELAPSED_MINUTES and vol > 0:
                rel = vol / (st["avg_volume"] * fraction)
            cands.append({"symbol": sym, "prior_close": st["prior_close"], "last_price": trade.price,
                          "last_time": ny_iso(trade.timestamp), "gap_pct": round(gap, 4), "volume_so_far": vol,
                          "relative_volume": None if rel is None else round(rel, 4)})
    for rank, c in enumerate(sorted(cands, key=lambda c: (-c["gap_pct"], c["symbol"])), 1):
        c["gap_rank"] = rank
    for rank, c in enumerate(sorted(cands, key=lambda c: (-(c["relative_volume"] if c["relative_volume"] is not None
                                                            else -1), c["symbol"])), 1):
        c["relative_volume_rank"] = rank
    cands.sort(key=lambda c: (c["gap_rank"] + c["relative_volume_rank"], -c["gap_pct"], c["symbol"]))
    for rank, c in enumerate(cands, 1):
        c["rank"] = rank
    n = ctx.counts
    req = {"assets": n.get("assets", 0), "calendar": n.get("calendar", 0), "daily_bars": n.get("daily_bars", 0),
           "snapshots": n.get("snapshots", 0)}
    req["total"] = sum(req.values())
    return {"fetched_at": stamp(now), "feed": FEED, "date": today.isoformat(), "session_elapsed_minutes": round(max(elapsed, 0), 1),
            "floors": {"min_prior_close": MIN_PRIOR_CLOSE, "min_median_dollar_volume": MIN_MEDIAN_DOLLAR_VOLUME,
                       "sessions": HISTORY},
            "volume_note": VOLUME_NOTE, "relative_volume_method": RELVOL_METHOD,
            "universe": counts, "gap_up_found": len(cands), "dropped": dropped,
            "requests": req, "cache": {"universe": u_cache, "daily_stats": d_cache},
            "candidates": cands[:top]}
