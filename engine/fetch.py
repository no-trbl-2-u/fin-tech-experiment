"""Mechanical daily-bar fetch from Alpaca market data (no strategy, no orders).

fetch_daily_bars(symbol, start, end, client=None, feed="iex", adjustment="all") -> list[Row]
write_bars(rows, csv_path, symbol, feed, adjustment) writes the same CSV format as
data/raw/spy_daily.csv (date,open,high,low,close,volume) plus <name>.meta.json.
compare_csv(a_path, b_path) lists rows that differ between two CSVs.

Rules:
- alpaca-py is imported lazily, only when no client is injected. Keys come from the
  environment (APCA_API_KEY_ID / APCA_API_SECRET_KEY) and are never stored or logged.
- A bar's date is its timestamp converted to America/New_York (daily bars are stamped
  at the session's start, 04:00 or 05:00 UTC).
- Output is validated (ascending, no duplicates, positive prices) and fails closed.
- write_bars refuses to overwrite an existing file unless overwrite=True.
- Crypto (asset_class="crypto"): alpaca-py CryptoHistoricalDataClient.get_crypto_bars, symbol
  like BTC/USD, 1Day bars. A bar's date is its timestamp in UTC (24/7 market, daily bars
  are taken to cover a UTC day; see engine.data). feed and adjustment do not apply and are
  ignored. Crypto data needs no key; keys are passed only if both env vars are set.
- Free plan: IEX feed only for recent data, 200 historical calls a minute
  (docs/ACCOUNT-FACTS.md). One fetch is one paginated request, far below that.
- IEX prices and volume differ from SIP (data/raw/spy_daily.csv is SIP): --compare
  will report volume mismatches by design; prices are within tolerance only roughly.
"""
import csv
import json
import math
import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from engine.data import COLUMNS

NY = ZoneInfo("America/New_York")
ENV_KEY, ENV_SECRET = "APCA_API_KEY_ID", "APCA_API_SECRET_KEY"
FEEDS = ("iex", "sip", "otc")
ADJUSTMENTS = ("raw", "split", "dividend", "all")
# alpaca-py's Adjustment enum: raw = unadjusted, split = stock splits only, dividend = dividends
# only, all = every corporate action. So these two give prices with dividends counted in.
DIVIDEND_ADJUSTMENTS = ("dividend", "all")


class FetchError(Exception):
    pass


@dataclass(frozen=True)
class Row:
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


def _to_date(ts, tz=NY):
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            raise FetchError("bar timestamp must be timezone-aware")
        return ts.astimezone(tz).date()
    if isinstance(ts, date):
        return ts
    raise FetchError(f"bad bar timestamp: {type(ts).__name__}")


def _alpaca_request(symbol, start, end, feed, adjustment):  # pragma: no cover - needs alpaca-py
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame
    return StockBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame.Day,
                            start=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc),
                            end=datetime.combine(end, datetime.max.time(), tzinfo=timezone.utc),
                            adjustment=Adjustment(adjustment), feed=DataFeed(feed))


def _alpaca_crypto_request(symbol, start, end, feed=None, adjustment=None):  # pragma: no cover - needs alpaca-py
    from alpaca.data.requests import CryptoBarsRequest
    from alpaca.data.timeframe import TimeFrame
    return CryptoBarsRequest(symbol_or_symbols=symbol, timeframe=TimeFrame.Day,
                             start=datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc),
                             end=datetime.combine(end, datetime.max.time(), tzinfo=timezone.utc))


def _alpaca_crypto_client(env):  # pragma: no cover - needs alpaca-py
    from alpaca.data.historical import CryptoHistoricalDataClient
    key, secret = env.get(ENV_KEY), env.get(ENV_SECRET)
    return CryptoHistoricalDataClient(key, secret) if key and secret else CryptoHistoricalDataClient()


def _alpaca_client(env):  # pragma: no cover - needs alpaca-py
    key, secret = env.get(ENV_KEY), env.get(ENV_SECRET)
    if not key or not secret:
        raise FetchError(f"{ENV_KEY} and {ENV_SECRET} must be set in the environment")
    from alpaca.data.historical import StockHistoricalDataClient
    return StockHistoricalDataClient(key, secret)


def validate_rows(rows):
    prev = None
    for r in rows:
        for name in ("open", "high", "low", "close"):
            v = getattr(r, name)
            if not (isinstance(v, float) and math.isfinite(v) and v > 0):
                raise FetchError(f"{r.date}: {name} must be a positive finite number")
        if not (isinstance(r.volume, float) and math.isfinite(r.volume) and r.volume >= 0):
            raise FetchError(f"{r.date}: volume must be a non-negative finite number")
        if prev is not None and r.date <= prev:
            raise FetchError(f"dates not strictly ascending at {r.date}")
        prev = r.date
    return rows


def fetch_daily_bars(symbol, start, end, client=None, feed="iex", adjustment="all",
                     env=None, request_builder=None, asset_class="us_equity"):
    """Return validated daily Rows for symbol in [start, end] (dates). Mechanical only."""
    if asset_class not in ("us_equity", "crypto"):
        raise FetchError("asset_class must be us_equity or crypto")
    crypto = asset_class == "crypto"
    if feed not in FEEDS:
        raise FetchError(f"feed must be one of {FEEDS}")
    if adjustment not in ADJUSTMENTS:
        raise FetchError(f"adjustment must be one of {ADJUSTMENTS}")
    if not isinstance(start, date) or not isinstance(end, date) or start > end:
        raise FetchError("start and end must be dates with start <= end")
    env = os.environ if env is None else env
    if client is None:
        client = _alpaca_crypto_client(env) if crypto else _alpaca_client(env)
    build = request_builder or (_alpaca_crypto_request if crypto else _alpaca_request)
    tz = timezone.utc if crypto else NY
    try:
        get = client.get_crypto_bars if crypto else client.get_stock_bars
        res = get(build(symbol, start, end, feed, adjustment))
        series = res.data.get(symbol, []) if hasattr(res, "data") else res[symbol]
        rows = [Row(_to_date(b.timestamp, tz), float(b.open), float(b.high), float(b.low),
                    float(b.close), float(b.volume)) for b in series]
    except FetchError:
        raise
    except Exception as e:  # name the type only: messages may echo request details
        raise FetchError(f"fetch failed: {type(e).__name__}")
    if not rows:
        raise FetchError(f"no bars returned for {symbol} {start}..{end}")
    rows.sort(key=lambda r: r.date)
    return validate_rows(rows)


def includes_dividends(adjustment):
    """True or False for one of ADJUSTMENTS; None for anything else (unknown is never True)."""
    if not isinstance(adjustment, str) or adjustment not in ADJUSTMENTS:
        return None
    return adjustment in DIVIDEND_ADJUSTMENTS


def _num(x):
    return str(int(x)) if float(x).is_integer() else f"{x:.10g}"


def meta_path(csv_path):
    p = str(csv_path)
    return (p[:-4] if p.endswith(".csv") else p) + ".meta.json"


def write_bars(rows, csv_path, symbol, feed, adjustment, now=None, overwrite=False,
               asset_class="us_equity"):
    """Write rows as CSV (same format as data/raw/spy_daily.csv) and a meta JSON."""
    validate_rows(rows)
    mp = meta_path(csv_path)
    if not overwrite:
        for p in (str(csv_path), mp):
            if os.path.exists(p):
                raise FetchError(f"{p} already exists; refusing to overwrite")
    d = os.path.dirname(str(csv_path))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([r.date.isoformat(), _num(r.open), _num(r.high), _num(r.low),
                        _num(r.close), _num(r.volume)])
    now = now or datetime.now(timezone.utc)
    src = ("alpaca-py CryptoHistoricalDataClient.get_crypto_bars" if asset_class == "crypto"
           else "alpaca-py StockHistoricalDataClient.get_stock_bars")
    meta = {"source": src, "asset_class": asset_class, "symbol": symbol,
            "timeframe": "1Day", "feed": feed, "adjustment": adjustment,
            "fetched_at_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "first_date": rows[0].date.isoformat(), "last_date": rows[-1].date.isoformat(),
            "row_count": len(rows)}
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    return meta


def read_csv_rows(path):
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or [c.strip().lower() for c in reader.fieldnames] != list(COLUMNS):
            raise FetchError(f"{path}: header must be exactly {','.join(COLUMNS)}")
        for n, r in enumerate(reader, start=2):
            try:
                out[date.fromisoformat(r["date"].strip())] = tuple(float(r[k]) for k in COLUMNS[1:])
            except (ValueError, TypeError, KeyError) as e:
                raise FetchError(f"{path} line {n}: unparseable row ({e})")
    return out


def compare_csv(a_path, b_path, price_tol=0.0051, volume_tol=0.0, ignore_volume=False):
    """Diff two bar CSVs. Prices match within price_tol (absolute), volume within
    volume_tol (relative). Returns dict: only_in_a, only_in_b, mismatches
    [(date, field, a, b)], compared, ok."""
    a, b = read_csv_rows(a_path), read_csv_rows(b_path)
    mism = []
    for d in sorted(set(a) & set(b)):
        for i, name in enumerate(COLUMNS[1:]):
            x, y = a[d][i], b[d][i]
            if name == "volume":
                if ignore_volume:
                    continue
                bad = abs(x - y) > volume_tol * max(abs(x), abs(y))
            else:
                bad = abs(x - y) > price_tol
            if bad:
                mism.append((d.isoformat(), name, x, y))
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    return {"compared": len(set(a) & set(b)), "only_in_a": [d.isoformat() for d in only_a],
            "only_in_b": [d.isoformat() for d in only_b], "mismatches": mism,
            "ok": not (mism or only_a or only_b)}
