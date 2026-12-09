"""Mechanical daily-bar fetch from Alpaca market data (no strategy, no orders).

fetch_daily_bars(symbol, start, end, client=None, feed="iex", adjustment="all") -> list[Row]
write_bars(rows, csv_path, symbol, feed, adjustment) writes the same CSV format as
data/raw/spy_daily.csv (date,open,high,low,close,volume) plus <name>.meta.json.
compare_csv(a_path, b_path) lists rows that differ between two CSVs.

Rules:
- alpaca-py is imported lazily, only when no client is injected. Keys come from the
  environment (APCA_API_KEY_ID / APCA_API_SECRET_KEY first, else ALPACA_API_KEY /
  ALPACA_API_SECRET; engine.envkeys) and are never stored or logged.
- A bar's date is its timestamp converted to America/New_York (daily bars are stamped
  at the session's start, 04:00 or 05:00 UTC).
- Output is validated (ascending, no duplicates, positive prices, high not below low) and fails closed.
- Rows dated outside [start, end] are dropped, and so is a bar whose session has not ended yet; both
  are said in FetchResult.notes. Sessions with no bar (and a first bar later than start) are listed in
  FetchResult.gaps and in the meta file; they are warnings, never a refusal.
- write_bars refuses to overwrite an existing file unless overwrite=True. The data and meta files are written
  as a pair (temporary files, then renames; a failure leaves neither new file) and the meta file carries
  csv_sha256, the sha256 of the data file's bytes.
- read_csv_rows refuses a repeated date, naming the date and both line numbers.
- Crypto (asset_class="crypto"): alpaca-py CryptoHistoricalDataClient.get_crypto_bars, symbol
  like BTC/USD, 1Day bars. A bar's date is its timestamp in UTC (24/7 market, daily bars
  are taken to cover a UTC day; see engine.data). feed and adjustment do not apply and are
  ignored. Crypto data needs no key; keys are passed only if one pair of names is set.
- Free plan: IEX feed only for recent data, 200 historical calls a minute
  (docs/ACCOUNT-FACTS.md). One fetch is one paginated request, far below that.
- IEX prices and volume differ from SIP (data/raw/spy_daily.csv is SIP): --compare
  will report volume mismatches by design; prices are within tolerance only roughly.
"""
import csv
import hashlib
import io
import json
import math
import os
import shutil
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from engine import envkeys
from engine.data import BAR_ADJUSTMENTS, COLUMNS, DataError, SessionClock, bars_adjustment

NY = ZoneInfo("America/New_York")
FEEDS = ("iex", "sip", "otc")
ADJUSTMENTS = BAR_ADJUSTMENTS
# alpaca-py's Adjustment enum: raw = unadjusted, split = stock splits only, dividend = dividends
# only, all = every corporate action. So these two give prices with dividends counted in.
DIVIDEND_ADJUSTMENTS = ("dividend", "all")


class FetchError(Exception):
    pass


@dataclass(frozen=True)
class FetchResult:
    rows: list
    notes: list      # what was dropped or late, one sentence each
    gaps: list       # expected sessions with no bar (dates)
    outside: tuple = ()   # dates the feed returned outside [start, end] (dropped)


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
    key, secret = envkeys.resolve(env)
    return CryptoHistoricalDataClient(key, secret) if key and secret else CryptoHistoricalDataClient()


def _alpaca_client(env):  # pragma: no cover - needs alpaca-py
    key, secret = envkeys.resolve(env)
    if not key or not secret:
        raise FetchError(envkeys.MISSING)
    from alpaca.data.historical import StockHistoricalDataClient
    return StockHistoricalDataClient(key, secret)


def validate_rows(rows):
    prev = None
    for r in rows:
        for name in ("open", "high", "low", "close"):
            v = getattr(r, name)
            if not (isinstance(v, float) and math.isfinite(v) and v > 0):
                raise FetchError(f"{r.date}: {name} must be a positive finite number")
        if r.high < r.low:
            raise FetchError(f"{r.date}: high {r.high:g} is below low {r.low:g}")
        if not (isinstance(r.volume, float) and math.isfinite(r.volume) and r.volume >= 0):
            raise FetchError(f"{r.date}: volume must be a non-negative finite number")
        if prev is not None and r.date <= prev:
            raise FetchError(f"dates not strictly ascending at {r.date}")
        prev = r.date
    return rows


def fetch_daily_bars(symbol, start, end, client=None, feed="iex", adjustment="all",
                     env=None, request_builder=None, asset_class="us_equity", now=None):
    """Return validated daily Rows for symbol in [start, end] (dates). Mechanical only.
    Rows outside the dates and a bar whose session has not ended are dropped; use
    fetch_daily_bars_report to also get what was dropped and the gaps."""
    return fetch_daily_bars_report(symbol, start, end, client=client, feed=feed, adjustment=adjustment,
                                   env=env, request_builder=request_builder, asset_class=asset_class,
                                   now=now).rows


def _session_end(clock, d):
    try:
        return clock.close(d)
    except DataError:                     # not a calendar session: use the plain 16:00 New York close
        return datetime.combine(d, time(16, 0), tzinfo=NY).astimezone(timezone.utc)


def fetch_daily_bars_report(symbol, start, end, client=None, feed="iex", adjustment="all",
                            env=None, request_builder=None, asset_class="us_equity", now=None):
    """fetch_daily_bars with the report: a FetchResult(rows, notes, gaps)."""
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
    validate_rows(rows)
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    notes, outside = [], ()
    inside = [r for r in rows if start <= r.date <= end]
    if len(inside) != len(rows):
        outside = tuple(r.date for r in rows if not start <= r.date <= end)
        out = [d.isoformat() for d in outside]
        notes.append(f"dropped {len(out)} row(s) dated outside {start}..{end}: {_short(out)}")
    clock = SessionClock(start, end, asset_class=asset_class)
    done = [r for r in inside if _session_end(clock, r.date) <= now]
    if len(done) != len(inside):
        forming = [r.date.isoformat() for r in inside if _session_end(clock, r.date) > now]
        notes.append(f"dropped {len(forming)} bar(s) whose session has not ended: {_short(forming)}")
    if not done:
        raise FetchError(f"no finished bars for {symbol} {start}..{end}")
    have = {r.date for r in done}
    expected = [d for d in clock.sessions(start, end) if _session_end(clock, d) <= now]
    gaps = [d for d in expected if d not in have]
    if gaps and gaps[0] == expected[0]:
        notes.append(f"first bar {done[0].date} is later than the first session {expected[0]} asked for")
    if gaps:
        notes.append(f"{len(gaps)} session(s) with no bar: {_short([d.isoformat() for d in gaps])}")
        if asset_class != "crypto" and not clock.uses_calendar:
            notes.append("exchange_calendars is not installed: holidays may be listed as gaps")
    return FetchResult(done, notes, gaps, outside)


def _short(items, n=10):
    return ", ".join(items[:n]) + (f", ... ({len(items)} in all)" if len(items) > n else "")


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
               asset_class="us_equity", report=None):
    """Write rows as CSV (same format as data/raw/spy_daily.csv) and a meta JSON. With a FetchResult
    as `report`, the meta file also lists its gaps and notes."""
    validate_rows(rows)
    mp = meta_path(csv_path)
    if not overwrite:
        for p in (str(csv_path), mp):
            if os.path.exists(p):
                raise FetchError(f"{p} already exists; refusing to overwrite")
    d = os.path.dirname(str(csv_path))
    if d:
        os.makedirs(d, exist_ok=True)
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(COLUMNS)
    for r in rows:
        w.writerow([r.date.isoformat(), _num(r.open), _num(r.high), _num(r.low),
                    _num(r.close), _num(r.volume)])
    data = buf.getvalue().encode("utf-8")
    now = now or datetime.now(timezone.utc)
    src = ("alpaca-py CryptoHistoricalDataClient.get_crypto_bars" if asset_class == "crypto"
           else "alpaca-py StockHistoricalDataClient.get_stock_bars")
    meta = {"source": src, "asset_class": asset_class, "symbol": symbol,
            "timeframe": "1Day", "feed": feed, "adjustment": adjustment,
            "fetched_at_utc": now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "first_date": rows[0].date.isoformat(), "last_date": rows[-1].date.isoformat(),
            "row_count": len(rows)}
    if report is not None:
        meta["gaps"] = [d.isoformat() for d in report.gaps]
        meta["notes"] = list(report.notes)
    meta["csv_sha256"] = hashlib.sha256(data).hexdigest()
    _write_pair(str(csv_path), data, mp,
                (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return meta


def _write_pair(csv_path, data, mp, meta_bytes):
    """Write both files through temporary files and renames; a failure leaves neither new file
    (an overwritten pair is put back as it was)."""
    tmps, backup, renamed = [], None, []
    try:
        for target, blob in ((csv_path, data), (mp, meta_bytes)):
            tmp = f"{target}.tmp{os.getpid()}"
            tmps.append(tmp)
            with open(tmp, "wb") as f:
                f.write(blob)
        if os.path.exists(csv_path):
            backup = f"{csv_path}.bak{os.getpid()}"
            tmps.append(backup)
            shutil.copy2(csv_path, backup)
        os.replace(tmps[0], csv_path)
        renamed.append(csv_path)
        os.replace(tmps[1], mp)
    except BaseException:
        if csv_path in renamed:
            if backup is not None:
                os.replace(backup, csv_path)
            else:
                os.remove(csv_path)
        raise
    finally:
        for t in tmps:
            if os.path.exists(t):
                os.remove(t)


def read_csv_rows(path):
    out, seen = {}, {}
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or [c.strip().lower() for c in reader.fieldnames] != list(COLUMNS):
            raise FetchError(f"{path}: header must be exactly {','.join(COLUMNS)}")
        for n, r in enumerate(reader, start=2):
            try:
                d = date.fromisoformat(r["date"].strip())
                vals = tuple(float(r[k]) for k in COLUMNS[1:])
            except (ValueError, TypeError, KeyError) as e:
                raise FetchError(f"{path} line {n}: unparseable row ({e})")
            if d in seen:
                raise FetchError(f"{path}: date {d} repeats on line {seen[d]} and line {n}")
            seen[d] = n
            out[d] = vals
    return out


def compare_csv(a_path, b_path, price_tol=0.0051, volume_tol=0.0, ignore_volume=False):
    """Diff two bar CSVs. Prices match within price_tol (absolute), volume within
    volume_tol (relative). Returns dict: only_in_a, only_in_b, mismatches
    [(date, field, a, b)], compared, ok. Raises FetchError for two files whose metas name two known,
    different adjustments (an `all` file against a `raw` one): their prices differ by design (A44)."""
    adj_a, adj_b = bars_adjustment(a_path), bars_adjustment(b_path)
    if adj_a is not None and adj_b is not None and adj_a != adj_b:
        raise FetchError(f"cannot compare bars of different adjustments: {a_path} is {adj_a!r}, {b_path} is {adj_b!r}")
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
