"""Fetch 5-minute and daily SIP bars into data/intraday/ after a probe (spec 29, chunk 29.1, A1, A2; D123).

run_intake(symbols, start, end, timeframes, feed, ...) -> {"probe": ..., "first_5min_date": ..., "files": ...}
check_request(...) is the whole refusal list, run before any client exists or is called.
load_5min(path), load_daily(path), verify_folder(folder) read stored files back and fail closed.

Rules:
- Past data only (ADR-0039): an end after 2024-12-02 (engine.holdout.TUNING_END) is refused before the
  client is touched, and a stored or loaded bar dated after it fails.
- Timeframes: "5Min" and "1Day" only. Feed: "sip", explicit in every request; another feed only when the
  owner's flag `allow_feed` names exactly that feed (and it is one of fetch.FEEDS). Output: only inside
  <root>/data/intraday/ (symlinks resolved); a symbol must be plain capital letters, so it cannot name a path.
- The first client call is the probe: SPY 5-minute bars for one session dated before 2024-12-03, on the
  requested feed. Refused or empty: the answer is written to manifest.json, ProbeRefused is raised, and
  nothing else is fetched on any feed. No fallback to IEX or any other feed is ever tried here (D123).
- After the probe the first date that returns SPY 5-minute bars is asked for (one request, limit 1) and
  recorded in the manifest.
- 5-minute rows: `datetime` is New York wall-clock "YYYY-MM-DD HH:MM", the bar's start. Pre- and after-hours
  bars the feed returns are dropped at fetch (counted in the meta notes); the file holds 09:30 to 15:55
  starts only. Validation (on write and on every load): ascending with no repeat, finite positive prices,
  high not below low, volume not negative, on the 5-minute grid, 09:30 to 16:00 only, dated on or before
  2024-12-02, the meta file present with the sha256 and row count of the data file.
- Daily files use the format of engine/fetch.py (`date,open,high,low,close,volume`), via its fetcher.
- Adjustment is split-only (D118). alpaca-py is imported lazily, only when a real client is built; keys come
  only through engine.envkeys and are never stored, logged or put in a message. A provider's error text is
  never repeated (only the exception type).
- manifest.json (in the folder): the probe (date, request, feed, answer, bars, time), first_5min_date per
  symbol, and each stored file's sha256, rows, first and last. Written atomically; it is the only file
  besides the data and meta pairs. No existing data file is overwritten.
- Nothing here imports an order path or places an order. The only calls are bar reads.
"""
import csv
import hashlib
import io
import json
import math
import os
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from engine import envkeys, holdout
from engine.fetch import FEEDS, FetchError, Row, _num, _write_pair, fetch_daily_bars_report, meta_path
from engine.fetch import validate_rows as _validate_daily_rows
from engine.fetch import NY
from engine.intraday import clock

CUTOFF = holdout.TUNING_END                  # 2024-12-02: no bar after this day
TIMEFRAMES = ("5Min", "1Day")
DEFAULT_FEED = "sip"
ADJUSTMENT = "split"
PROBE_SYMBOL = "SPY"
PROBE_DAY = date(2024, 11, 26)               # a full session, before the cutoff
HISTORY_START = date(2016, 1, 1)             # where the first-date search begins (the charter window)
FOLDER = ("data", "intraday")
MANIFEST = "manifest.json"
HEADER_5MIN = ("datetime", "open", "high", "low", "close", "volume")
HEADER_DAILY = ("date", "open", "high", "low", "close", "volume")
_SYMBOL = re.compile(r"[A-Z]{1,5}")           # used with fullmatch: "SPY\n" does not pass
REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class IntakeError(ValueError):
    """A request the intake refuses, or a stored file that does not validate. Nothing is written."""


class ProbeRefused(IntakeError):
    """The probe found no SIP bars. The answer is in the manifest; nothing else was fetched."""


class Bar:
    __slots__ = ("dt", "open", "high", "low", "close", "volume")

    def __init__(self, dt, open, high, low, close, volume):
        self.dt, self.open, self.high, self.low, self.close, self.volume = dt, open, high, low, close, volume


def _stem(symbol, timeframe):
    return f"{symbol}_{'5min' if timeframe == '5Min' else '1day'}"


def folder_of(root):
    return Path(root).joinpath(*FOLDER)


def _inside(out_dir, root):
    base = os.path.join(os.path.realpath(root), *FOLDER)      # the folder itself is not resolved: a symlink there is out
    target = os.path.realpath(out_dir)
    return target == base or target.startswith(base + os.sep)


def check_request(symbol, start, end, timeframe, feed, out_dir, root=None, allow_feed=None):
    """Raise IntakeError for anything this intake refuses. Pure: no client, no file touched."""
    root = REPO_ROOT if root is None else root
    if not isinstance(symbol, str) or not _SYMBOL.fullmatch(symbol):
        raise IntakeError("symbol: must be 1 to 5 capital letters")
    if not isinstance(start, date) or not isinstance(end, date) or isinstance(start, datetime) \
            or isinstance(end, datetime):
        raise IntakeError("start and end must be dates")
    if start > end:
        raise IntakeError(f"start {start} is after end {end}")
    if end > CUTOFF:
        raise IntakeError(f"end {end} is after {CUTOFF}: nothing dated after {CUTOFF} may be requested (ADR-0039)")
    if timeframe not in TIMEFRAMES:
        raise IntakeError(f"timeframe must be one of {TIMEFRAMES}, not {timeframe!r}")
    if feed not in FEEDS:
        raise IntakeError(f"feed must be one of {FEEDS}, not {feed!r}")
    if feed != DEFAULT_FEED and allow_feed != feed:
        raise IntakeError(f"feed {feed!r} is refused: only {DEFAULT_FEED!r} unless the owner's flag names {feed!r}")
    if not _inside(out_dir, root):
        raise IntakeError(f"output folder {out_dir} is outside {'/'.join(FOLDER)}/")


# ---- requests and client ------------------------------------------------------------------------------

def _alpaca_request(symbol, start, end, timeframe, feed, adjustment, limit=None):  # pragma: no cover - needs alpaca-py
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    tf = TimeFrame(5, TimeFrameUnit.Minute) if timeframe == "5Min" else TimeFrame.Day
    kw = {"limit": limit} if limit else {}
    return StockBarsRequest(symbol_or_symbols=symbol, timeframe=tf,
                            start=datetime.combine(start, time.min, tzinfo=NY),
                            end=datetime.combine(end, time(23, 59, 59), tzinfo=NY),
                            adjustment=Adjustment(adjustment), feed=DataFeed(feed), **kw)


def _alpaca_client(env):  # pragma: no cover - needs alpaca-py
    from alpaca.data.historical import StockHistoricalDataClient
    key, secret = envkeys.resolve(env)
    return StockHistoricalDataClient(key, secret)


def _bars_of(client, req, symbol):
    res = client.get_stock_bars(req)
    return res.data.get(symbol, []) if hasattr(res, "data") else res[symbol]


def _ny(ts):
    if not isinstance(ts, datetime) or ts.tzinfo is None:
        raise IntakeError("bar timestamp must be timezone-aware")
    return ts.astimezone(NY).replace(tzinfo=None)


# ---- early closes -------------------------------------------------------------------------------------

def early_close_days(first, last):
    """The set of sessions in [first, last] that close at 1:00 pm, from the XNYS calendar (D127), read once.
    Raises IntakeError when the calendar is not available: the intake fails closed without it."""
    try:
        cal, pd = clock._calendar(first, last)
        out = set()
        for ts in cal.sessions_in_range(pd.Timestamp(first), pd.Timestamp(last)):
            c = cal.session_close(ts).tz_convert("America/New_York")
            if time(c.hour, c.minute) == clock.EARLY_CLOSE:
                out.add(ts.date())
        return out
    except clock.ClockError as e:
        raise IntakeError(str(e))


def _close_of(day, early):
    return clock.EARLY_CLOSE if day in early else clock.REGULAR_CLOSE


# ---- the probe ----------------------------------------------------------------------------------------

def _now_utc(now):
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc)


def probe(client, build, feed, now=None):
    """One request: SPY 5-minute bars of PROBE_DAY on `feed`. Returns the manifest's probe record."""
    assert PROBE_DAY <= CUTOFF
    rec = {"symbol": PROBE_SYMBOL, "date": PROBE_DAY.isoformat(), "timeframe": "5Min", "feed": feed,
           "adjustment": ADJUSTMENT, "request": f"{PROBE_SYMBOL} 5Min {PROBE_DAY} feed={feed}",
           "at_utc": _now_utc(now).strftime("%Y-%m-%dT%H:%M:%SZ"), "answer": None, "bars": 0}
    try:
        bars = _bars_of(client, build(PROBE_SYMBOL, PROBE_DAY, PROBE_DAY, "5Min", feed, ADJUSTMENT), PROBE_SYMBOL)
    except Exception as e:  # name the type only: a message may echo request details
        rec["answer"], rec["error_type"] = "refused", type(e).__name__
        return rec
    rec["bars"] = len(bars)
    rec["answer"] = "served" if bars else "empty"
    return rec


def _probe_message(rec):
    return (f"the probe was not served: SPY 5-minute bars for {rec['date']} on feed {rec['feed']!r} came back "
            f"{rec['answer']}{' (' + rec['error_type'] + ')' if rec.get('error_type') else ''}. The account may not "
            "be entitled to SIP history. Nothing was fetched, on SIP or on any other feed, and no fallback was "
            "tried (D123). The answer is in the manifest. The run waits for the owner.")


# ---- manifest -----------------------------------------------------------------------------------------

def _read_manifest(folder):
    p = Path(folder) / MANIFEST
    if not p.exists():
        return {"version": 1, "probe": None, "first_5min_date": {}, "files": {}}
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise IntakeError(f"{p}: the manifest does not parse")
    if not isinstance(m, dict) or not isinstance(m.get("files"), dict):
        raise IntakeError(f"{p}: the manifest has no file list")
    m.setdefault("first_5min_date", {})
    m.setdefault("probe", None)
    return m


def _write_manifest(folder, m):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / f"{MANIFEST}.tmp{os.getpid()}"
    try:
        tmp.write_text(json.dumps(m, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, folder / MANIFEST)
    finally:
        if tmp.exists():
            tmp.unlink()


# ---- validation and load ------------------------------------------------------------------------------

def validate_5min(rows, label="5-minute bars"):
    """Raise IntakeError unless every rule of the data contract holds. Returns rows."""
    for r in rows:
        if not isinstance(r.dt, datetime) or r.dt.tzinfo is not None:
            raise IntakeError(f"{label}: a bar time must be New York wall-clock with no zone")
    early = early_close_days(min(r.dt.date() for r in rows), max(r.dt.date() for r in rows)) if rows else set()
    prev = None
    for r in rows:
        at = r.dt.strftime("%Y-%m-%d %H:%M")
        if r.dt.date() > CUTOFF:
            raise IntakeError(f"{label}: {at} is after {CUTOFF}")
        close = _close_of(r.dt.date(), early)
        try:
            clock.slot_index(r.dt.time(), close)
        except clock.ClockError:
            if close == clock.EARLY_CLOSE:
                raise IntakeError(f"{label}: {at} is at or after the 1:00 pm close of an early-close day "
                                  f"(a bar start from 09:30 to 12:55)")
            raise IntakeError(f"{label}: {at} is not on the 5-minute grid inside 09:30 to 16:00 "
                              f"(a bar start from 09:30 to 15:55)")
        for name in ("open", "high", "low", "close"):
            v = getattr(r, name)
            if not (isinstance(v, float) and math.isfinite(v) and v > 0):
                raise IntakeError(f"{label}: {at}: {name} must be a positive finite number")
        if r.high < r.low:
            raise IntakeError(f"{label}: {at}: high {r.high:g} is below low {r.low:g}")
        if not (isinstance(r.volume, float) and math.isfinite(r.volume) and r.volume >= 0):
            raise IntakeError(f"{label}: {at}: volume must be a non-negative finite number")
        if prev is not None and r.dt <= prev:
            raise IntakeError(f"{label}: times not strictly ascending at {at}")
        prev = r.dt
    return rows


def _meta_for(path):
    mp = meta_path(path)
    try:
        meta = json.loads(Path(mp).read_text(encoding="utf-8"))
    except OSError:
        raise IntakeError(f"{path}: the meta file {mp} is missing")
    except ValueError:
        raise IntakeError(f"{mp}: the meta file does not parse")
    if not isinstance(meta, dict):
        raise IntakeError(f"{mp}: the meta file is not an object")
    return meta


def _check_hash(path, meta):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != meta.get("csv_sha256"):
        raise IntakeError(f"{path}: sha256 does not match the meta file")
    return data


def _read_csv(path, header, label):
    meta = _meta_for(path)
    data = _check_hash(path, meta)
    reader = csv.reader(io.StringIO(data.decode("utf-8"), newline=""))
    got = next(reader, None)
    if got is None or [c.strip().lower() for c in got] != list(header):
        raise IntakeError(f"{path}: header must be exactly {','.join(header)}")
    out = []
    for n, line in enumerate(reader, start=2):
        if len(line) != len(header):
            raise IntakeError(f"{path} line {n}: unparseable row (wrong number of columns)")
        try:
            vals = tuple(float(x) for x in line[1:])
            key = datetime.strptime(line[0].strip(), "%Y-%m-%d %H:%M") if label == "5min" \
                else date.fromisoformat(line[0].strip())
        except (ValueError, TypeError):
            raise IntakeError(f"{path} line {n}: unparseable row")
        out.append((key, vals))
    if meta.get("row_count") != len(out):
        raise IntakeError(f"{path}: row_count in the meta file is {meta.get('row_count')}, the file has {len(out)}")
    return out


def load_5min(path):
    """A stored 5-minute file as a list of Bar, after the hash and every validation rule. Fails closed."""
    rows = [Bar(k, *v) for k, v in _read_csv(path, HEADER_5MIN, "5min")]
    if not rows:
        raise IntakeError(f"{path}: no rows")
    validate_5min(rows, label=str(path))
    return rows


def load_daily(path):
    """A stored daily file as a list of fetch.Row, after the hash and the daily rules. Fails closed."""
    raw = _read_csv(path, HEADER_DAILY, "daily")
    rows = [Row(k, *v) for k, v in raw]
    if not rows:
        raise IntakeError(f"{path}: no rows")
    try:
        _validate_daily_rows(rows)
    except FetchError as e:
        raise IntakeError(f"{path}: {e}")
    if rows[-1].date > CUTOFF:
        raise IntakeError(f"{path}: {rows[-1].date} is after {CUTOFF}")
    return rows


def verify_folder(folder):
    """Check every file the manifest lists: present, hash as listed, loads. Fails closed on any difference."""
    folder = Path(folder)
    if not (folder / MANIFEST).exists():
        raise IntakeError(f"{folder}: no {MANIFEST}")
    m = _read_manifest(folder)
    for name, rec in sorted(m["files"].items()):
        p = folder / name
        if not p.exists():
            raise IntakeError(f"{p}: listed in the manifest but missing")
        if hashlib.sha256(p.read_bytes()).hexdigest() != rec.get("sha256"):
            raise IntakeError(f"{p}: sha256 does not match the manifest")
        (load_5min if name.endswith("_5min.csv") else load_daily)(p)
    return m


# ---- fetch and write ----------------------------------------------------------------------------------

def _fetch_5min(client, build, symbol, start, end, feed):
    try:
        series = _bars_of(client, build(symbol, start, end, "5Min", feed, ADJUSTMENT), symbol)
        rows = [Bar(_ny(b.timestamp), float(b.open), float(b.high), float(b.low), float(b.close),
                    float(b.volume)) for b in series]
    except IntakeError:
        raise
    except Exception as e:
        raise IntakeError(f"fetch failed for {symbol} 5Min: {type(e).__name__}")
    notes = []
    inside = [r for r in rows if start <= r.dt.date() <= end]
    if len(inside) != len(rows):
        notes.append(f"dropped {len(rows) - len(inside)} bar(s) dated outside {start}..{end}")
    early = early_close_days(start, end)
    regular, off_hours, after_early = [], 0, 0
    for r in inside:
        try:
            clock.slot_index(r.dt.time(), clock.REGULAR_CLOSE)
        except clock.ClockError:
            off_hours += 1
            continue
        if r.dt.date() in early and r.dt.time() >= clock.EARLY_CLOSE:
            after_early += 1
            continue
        regular.append(r)
    if off_hours:
        notes.append(f"dropped {off_hours} bar(s) outside regular hours (09:30 to 16:00)")
    if after_early:
        notes.append(f"dropped {after_early} bar(s) at or after the 1:00 pm close of an early-close day")
    if not regular:
        raise IntakeError(f"no regular-hours bars returned for {symbol} 5Min {start}..{end}")
    regular.sort(key=lambda r: r.dt)
    validate_5min(regular, label=f"{symbol} 5Min")
    return regular, notes


def _write_5min(rows, path, symbol, feed, notes, now):
    mp = meta_path(path)
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER_5MIN)
    for r in rows:
        w.writerow([r.dt.strftime("%Y-%m-%d %H:%M"), _num(r.open), _num(r.high), _num(r.low), _num(r.close),
                    _num(r.volume)])
    data = buf.getvalue().encode("utf-8")
    meta = {"source": "alpaca-py StockHistoricalDataClient.get_stock_bars", "symbol": symbol, "feed": feed,
            "adjustment": ADJUSTMENT, "timeframe": "5Min", "timezone": "America/New_York",
            "fetched_at_utc": _now_utc(now).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "first_bar": rows[0].dt.strftime("%Y-%m-%d %H:%M"), "last_bar": rows[-1].dt.strftime("%Y-%m-%d %H:%M"),
            "row_count": len(rows), "notes": list(notes), "csv_sha256": hashlib.sha256(data).hexdigest()}
    _write_pair(str(path), data, mp, (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    return meta


def _daily_builder(build):
    return lambda symbol, start, end, feed, adjustment: build(symbol, start, end, "1Day", feed, adjustment)


def _write_daily(client, build, symbol, start, end, feed, path, now):
    from engine.fetch import write_bars
    try:
        rep = fetch_daily_bars_report(symbol, start, end, client=client, feed=feed, adjustment=ADJUSTMENT,
                                      request_builder=_daily_builder(build), now=now)
    except FetchError as e:
        raise IntakeError(f"daily fetch failed for {symbol}: {e}")
    if rep.rows[-1].date > CUTOFF:
        raise IntakeError(f"{symbol}: a daily bar after {CUTOFF}")
    return write_bars(rep.rows, str(path), symbol, feed, ADJUSTMENT, now=now, report=rep)


def run_intake(symbols, start, end, timeframes, feed=DEFAULT_FEED, client=None, request_builder=None, root=None,
               out_dir=None, allow_feed=None, env=None, now=None):
    """Probe, then fetch each symbol's bars for each timeframe into out_dir (default <root>/data/intraday).
    Returns {"probe", "first_5min_date", "files"}. Raises IntakeError (a refusal, before any client call) or
    ProbeRefused (after exactly one call; the manifest holds the answer)."""
    root = REPO_ROOT if root is None else root
    out_dir = folder_of(root) if out_dir is None else out_dir
    symbols, timeframes = list(symbols), list(timeframes)
    if not symbols or not timeframes:
        raise IntakeError("at least one symbol and one timeframe are required")
    for sym in symbols:
        for tf in timeframes:
            check_request(sym, start, end, tf, feed, out_dir, root, allow_feed)
    check_request(PROBE_SYMBOL, PROBE_DAY, PROBE_DAY, "5Min", feed, out_dir, root, allow_feed)
    folder = Path(out_dir)
    for sym in symbols:
        for tf in timeframes:
            for suffix in (".csv", ".meta.json"):
                p = folder / f"{_stem(sym, tf)}{suffix}"
                if p.exists():
                    raise IntakeError(f"{p} already exists; refusing to overwrite")
    if client is None:
        env = os.environ if env is None else env
        if envkeys.resolve(env) == (None, None):
            raise IntakeError(envkeys.MISSING)
        client = _alpaca_client(env)
    build = request_builder or _alpaca_request
    manifest = _read_manifest(folder)

    rec = probe(client, build, feed, now)
    manifest["probe"] = rec
    _write_manifest(folder, manifest)
    if rec["answer"] != "served":
        raise ProbeRefused(_probe_message(rec))

    first = manifest["first_5min_date"]
    if PROBE_SYMBOL not in first:
        try:
            got = _bars_of(client, build(PROBE_SYMBOL, HISTORY_START, CUTOFF, "5Min", feed, ADJUSTMENT, 1),
                           PROBE_SYMBOL)
            first[PROBE_SYMBOL] = _ny(got[0].timestamp).date().isoformat() if got else None
        except Exception as e:
            first[PROBE_SYMBOL] = None
            rec["first_date_error_type"] = type(e).__name__
        _write_manifest(folder, manifest)

    for sym in symbols:
        for tf in timeframes:
            path = folder / f"{_stem(sym, tf)}.csv"
            if tf == "5Min":
                rows, notes = _fetch_5min(client, build, sym, start, end, feed)
                meta = _write_5min(rows, path, sym, feed, notes, now)
                first_key, last_key = meta["first_bar"], meta["last_bar"]
            else:
                meta = _write_daily(client, build, sym, start, end, feed, path, now)
                first_key, last_key = meta["first_date"], meta["last_date"]
            manifest["files"][path.name] = {"sha256": meta["csv_sha256"], "rows": meta["row_count"],
                                            "symbol": sym, "timeframe": tf, "feed": feed,
                                            "adjustment": ADJUSTMENT, "first": first_key, "last": last_key}
            _write_manifest(folder, manifest)
    return {"probe": rec, "first_5min_date": dict(first), "files": dict(manifest["files"])}
