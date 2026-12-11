"""Fetch 5-minute USD-coin bars into data/intraday/crypto/ after a probe (spec 36, chunk 36.2, A2; D?cdt-universe).

run_intake(symbols, start, end, client=..., ...) -> {"probe": ..., "first_5min_date": ..., "files": ..., "no_bars": ...}
check_request(...) is the whole refusal list, run before any client exists or is called.
load_5min(path), verify_folder(folder) read stored files back and fail closed.

Rules:
- Past data only (ADR-0039): an end after 2024-12-02 (engine.holdout.TUNING_END) is refused before the client is
  built or touched, the request's end is 23:59:59 UTC on its last day, and a stored or loaded bar dated after
  2024-12-02 fails. Nothing here reads data/sealed/ or data/forward/.
- A symbol is `<COIN>/USD`: capital letters or digits, then `/USD`. The file name swaps the slash for a dash.
- The grid is the UTC day: 288 five-minute slots, bar starts 00:00 to 23:55. `datetime` in a file is UTC
  "YYYY-MM-DD HH:MM", the bar's start. A slot with no bar is a gap: counted in the meta file, never filled.
- The first client call is the probe: BTC/USD 5-minute bars of one UTC day dated before the end; the second is the
  first available BTC/USD bar (limit 1). An empty or refused probe is written to manifest.json, ProbeRefused is
  raised, and nothing else is fetched. There is no fallback.
- Validation (on write and on every load): ascending with no repeat, finite positive prices, high not below low,
  volume not negative, on the 5-minute grid, dated on or before 2024-12-02, the meta file present with the
  sha256 and row count of the data file.
- A coin with no bars in the window is recorded under `no_bars` in the manifest and no file is written; any other
  failure stops the run (the stored files are kept; start again to resume: a pair already stored is verified and
  skipped, never overwritten).
- alpaca-py is imported lazily, only when a real request or client is built. Crypto history needs no key. A
  provider's error text is never repeated (only the exception type).
- Output only inside <root>/data/intraday/crypto/ (symlinks resolved). Nothing here imports an order path.
- Past quotes (36.7, reported only): measure_spread asks, for each coin, for the quotes of up to 20 sample days spread over the
  days the coin was eligible (one request a day: the first 1,000 quotes from 12:00 UTC) and reports the median half spread in
  bps beside the assumed 5. A coin with no quotes says so (no number); nothing here gates and nothing is written.
"""
import csv
import hashlib
import io
import json
import math
import os
import re
import statistics
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from engine import holdout
from engine.fetch import FetchError, _num, _write_pair, meta_path

CUTOFF = holdout.TUNING_END                  # 2024-12-02: no bar after this day
TIMEFRAMES = ("5Min", "1Day")                # 1Day is used only by the delisted check (36.3); the intake stores 5Min
SLOTS = 288                                  # five-minute bars in a UTC day
STEP = timedelta(minutes=5)
PROBE_SYMBOL = "BTC/USD"
PROBE_DAY = date(2024, 11, 26)               # before the cutoff
HISTORY_START = date(2020, 1, 1)             # where the first-bar search begins (Alpaca's crypto history is expected from 2021)
LOCATION = "us"                              # alpaca-py's default crypto location; the request has no feed
FOLDER = ("data", "intraday", "crypto")
MANIFEST = "manifest.json"
HEADER_5MIN = ("datetime", "open", "high", "low", "close", "volume")
_SYMBOL = re.compile(r"[A-Z0-9]{1,10}/USD")   # used with fullmatch: "BTC/USD\n" does not pass
QUOTE_SAMPLE_DAYS = 20                       # past-quote sample: days a coin (36.7)
QUOTE_HOUR = 12                              # each sample day's request starts at 12:00 UTC and ends before 13:00
QUOTE_LIMIT = 1000                           # quotes read from it
REPO_ROOT = Path(__file__).resolve().parent.parent.parent


class IntakeError(ValueError):
    """A request the intake refuses, or a stored file that does not validate. Nothing is written."""


class ProbeRefused(IntakeError):
    """The probe found no bars. The answer is in the manifest; nothing else was fetched."""


class Bar:
    __slots__ = ("dt", "open", "high", "low", "close", "volume")

    def __init__(self, dt, open, high, low, close, volume):
        self.dt, self.open, self.high, self.low, self.close, self.volume = dt, open, high, low, close, volume


def stem(symbol):
    return f"{symbol.replace('/', '-')}_5min"


def folder_of(root):
    return Path(root).joinpath(*FOLDER)


def path_of(symbol, folder):
    return Path(folder) / f"{stem(symbol)}.csv"


def _inside(out_dir, root):
    base = os.path.join(os.path.realpath(root), *FOLDER)      # the folder itself is not resolved: a symlink there is out
    target = os.path.realpath(out_dir)
    return target == base or target.startswith(base + os.sep)


def check_request(symbol, start, end, out_dir, root=None, timeframe="5Min"):
    """Raise IntakeError for anything this intake refuses. Pure: no client, no file touched."""
    root = REPO_ROOT if root is None else root
    if not isinstance(symbol, str) or not _SYMBOL.fullmatch(symbol):
        raise IntakeError("symbol: must be <COIN>/USD, capital letters or digits then /USD")
    if not isinstance(start, date) or not isinstance(end, date) or isinstance(start, datetime) \
            or isinstance(end, datetime):
        raise IntakeError("start and end must be dates")
    if start > end:
        raise IntakeError(f"start {start} is after end {end}")
    if end > CUTOFF:
        raise IntakeError(f"end {end} is after {CUTOFF}: nothing dated after {CUTOFF} may be requested (ADR-0039)")
    if timeframe not in TIMEFRAMES:
        raise IntakeError(f"timeframe must be one of {TIMEFRAMES}, not {timeframe!r}")
    if not _inside(out_dir, root):
        raise IntakeError(f"output folder {out_dir} is outside {'/'.join(FOLDER)}/")


# ---- requests and client ------------------------------------------------------------------------------

def _alpaca_request(symbol, start, end, timeframe="5Min", limit=None):  # pragma: no cover - needs alpaca-py
    """The one request class: CryptoBarsRequest. 5Min is TimeFrame(5, Minute); 1Day (delisted check) is TimeFrame.Day.
    Start is 00:00 UTC of `start`; the end is 23:59:59 UTC of `end`, which check_request holds to 2024-12-02."""
    from alpaca.data.requests import CryptoBarsRequest
    from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
    assert end <= CUTOFF
    tf = TimeFrame(5, TimeFrameUnit.Minute) if timeframe == "5Min" else TimeFrame.Day
    kw = {"limit": limit} if limit else {}
    return CryptoBarsRequest(symbol_or_symbols=symbol, timeframe=tf,
                             start=datetime.combine(start, time.min, tzinfo=timezone.utc),
                             end=datetime.combine(end, time(23, 59, 59), tzinfo=timezone.utc), **kw)


def _alpaca_client(env):  # pragma: no cover - needs alpaca-py
    from engine.fetch import _alpaca_crypto_client
    return _alpaca_crypto_client(env)


def _bars_of(client, req, symbol):
    res = client.get_crypto_bars(req)
    return res.data.get(symbol, []) if hasattr(res, "data") else res[symbol]


def _utc(ts):
    if not isinstance(ts, datetime) or ts.tzinfo is None:
        raise IntakeError("bar timestamp must be timezone-aware")
    return ts.astimezone(timezone.utc).replace(tzinfo=None)


def _now_utc(now):
    return (now or datetime.now(timezone.utc)).astimezone(timezone.utc)


# ---- the probe ----------------------------------------------------------------------------------------

def probe(client, build, now=None):
    """One request: BTC/USD 5-minute bars of PROBE_DAY. Returns the manifest's probe record."""
    assert PROBE_DAY <= CUTOFF
    rec = {"symbol": PROBE_SYMBOL, "date": PROBE_DAY.isoformat(), "timeframe": "5Min", "location": LOCATION,
           "request": f"{PROBE_SYMBOL} 5Min {PROBE_DAY}", "at_utc": _now_utc(now).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "answer": None, "bars": 0}
    try:
        bars = _bars_of(client, build(PROBE_SYMBOL, PROBE_DAY, PROBE_DAY, "5Min"), PROBE_SYMBOL)
    except Exception as e:  # name the type only: a message may echo request details
        rec["answer"], rec["error_type"] = "refused", type(e).__name__
        return rec
    rec["bars"] = len(bars)
    rec["answer"] = "served" if bars else "empty"
    return rec


def _probe_message(rec):
    return (f"the probe was not served: {rec['symbol']} 5-minute bars for {rec['date']} came back {rec['answer']}"
            f"{' (' + rec['error_type'] + ')' if rec.get('error_type') else ''}. Nothing else was fetched and no "
            "fallback was tried. The answer is in the manifest. The run waits for the owner.")


# ---- manifest -----------------------------------------------------------------------------------------

def _read_manifest(folder):
    p = Path(folder) / MANIFEST
    if not p.exists():
        return {"version": 1, "probe": None, "first_5min_date": {}, "files": {}, "no_bars": {}}
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise IntakeError(f"{p}: the manifest does not parse")
    if not isinstance(m, dict) or not isinstance(m.get("files"), dict):
        raise IntakeError(f"{p}: the manifest has no file list")
    m.setdefault("first_5min_date", {})
    m.setdefault("probe", None)
    m.setdefault("no_bars", {})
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

def on_grid(dt):
    return dt.second == 0 and dt.microsecond == 0 and dt.minute % 5 == 0


def validate_5min(rows, label="5-minute bars"):
    """Raise IntakeError unless every rule of the data contract holds. Returns rows."""
    prev = None
    for r in rows:
        if not isinstance(r.dt, datetime) or r.dt.tzinfo is not None:
            raise IntakeError(f"{label}: a bar time must be UTC with no zone attached")
        at = r.dt.strftime("%Y-%m-%d %H:%M")
        if r.dt.date() > CUTOFF:
            raise IntakeError(f"{label}: {at} is after {CUTOFF}")
        if not on_grid(r.dt):
            raise IntakeError(f"{label}: {at} is not on the 5-minute grid (a bar start 00:00 to 23:55 UTC at a "
                              "multiple of five minutes)")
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


def _read_csv(path):
    meta = _meta_for(path)
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != meta.get("csv_sha256"):
        raise IntakeError(f"{path}: sha256 does not match the meta file")
    reader = csv.reader(io.StringIO(data.decode("utf-8"), newline=""))
    got = next(reader, None)
    if got is None or [c.strip().lower() for c in got] != list(HEADER_5MIN):
        raise IntakeError(f"{path}: header must be exactly {','.join(HEADER_5MIN)}")
    out = []
    for n, line in enumerate(reader, start=2):
        if len(line) != len(HEADER_5MIN):
            raise IntakeError(f"{path} line {n}: unparseable row (wrong number of columns)")
        try:
            vals = tuple(float(x) for x in line[1:])
            key = datetime.strptime(line[0].strip(), "%Y-%m-%d %H:%M")
        except (ValueError, TypeError):
            raise IntakeError(f"{path} line {n}: unparseable row")
        out.append(Bar(key, *vals))
    if meta.get("row_count") != len(out):
        raise IntakeError(f"{path}: row_count in the meta file is {meta.get('row_count')}, the file has {len(out)}")
    return out


def load_5min(path):
    """A stored 5-minute file as a list of Bar, after the hash and every validation rule. Fails closed."""
    rows = _read_csv(path)
    if not rows:
        raise IntakeError(f"{path}: no rows")
    validate_5min(rows, label=str(path))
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
        load_5min(p)
    return m


# ---- fetch and write ----------------------------------------------------------------------------------

def gap_slots(rows):
    """Slots with no bar between the first and the last bar, counted from the rows (never filled)."""
    if not rows:
        return 0
    return int((rows[-1].dt - rows[0].dt) / STEP) + 1 - len(rows)


def _fetch_5min(client, build, symbol, start, end):
    """The coin's bars on [start, end] (UTC dates), validated. [] when Alpaca returns none."""
    try:
        series = _bars_of(client, build(symbol, start, end, "5Min"), symbol)
        rows = [Bar(_utc(b.timestamp), float(b.open), float(b.high), float(b.low), float(b.close),
                    float(b.volume)) for b in series]
    except IntakeError:
        raise
    except Exception as e:
        raise IntakeError(f"fetch failed for {symbol} 5Min: {type(e).__name__}")
    notes = []
    inside = [r for r in rows if start <= r.dt.date() <= end]
    if len(inside) != len(rows):
        notes.append(f"dropped {len(rows) - len(inside)} bar(s) dated outside {start}..{end}")
    inside.sort(key=lambda r: r.dt)
    validate_5min(inside, label=f"{symbol} 5Min")
    return inside, notes


def _write_5min(rows, path, symbol, notes, now):
    mp = meta_path(path)
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(HEADER_5MIN)
    for r in rows:
        w.writerow([r.dt.strftime("%Y-%m-%d %H:%M"), _num(r.open), _num(r.high), _num(r.low), _num(r.close),
                    _num(r.volume)])
    data = buf.getvalue().encode("utf-8")
    meta = {"source": "alpaca-py CryptoHistoricalDataClient.get_crypto_bars", "symbol": symbol,
            "location": LOCATION, "timeframe": "5Min", "timezone": "UTC",
            "fetched_at_utc": _now_utc(now).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "first_bar": rows[0].dt.strftime("%Y-%m-%d %H:%M"), "last_bar": rows[-1].dt.strftime("%Y-%m-%d %H:%M"),
            "row_count": len(rows), "gap_slots": gap_slots(rows), "notes": list(notes),
            "csv_sha256": hashlib.sha256(data).hexdigest()}
    try:
        _write_pair(str(path), data, mp, (json.dumps(meta, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    except FetchError as e:
        raise IntakeError(str(e))
    return meta


def _file_record(symbol, meta):
    return {"sha256": meta["csv_sha256"], "rows": meta["row_count"], "symbol": symbol, "timeframe": "5Min",
            "location": LOCATION, "first": meta["first_bar"], "last": meta["last_bar"],
            "gap_slots": meta.get("gap_slots")}


def run_intake(symbols, start, end, client=None, request_builder=None, root=None, out_dir=None, env=None, now=None):
    """Probe, then fetch each symbol's 5-minute bars into out_dir (default <root>/data/intraday/crypto).
    Returns {"probe", "first_5min_date", "files", "no_bars"}. Raises IntakeError (a refusal, before any client is
    built or called) or ProbeRefused (after exactly one call; the manifest holds the answer)."""
    root = REPO_ROOT if root is None else root
    out_dir = folder_of(root) if out_dir is None else out_dir
    symbols = list(symbols)
    if not symbols:
        raise IntakeError("at least one symbol is required")
    for sym in symbols:
        check_request(sym, start, end, out_dir, root)
    check_request(PROBE_SYMBOL, PROBE_DAY, PROBE_DAY, out_dir, root)
    folder = Path(out_dir)
    for sym in symbols:
        p = path_of(sym, folder)
        if p.exists() != Path(meta_path(str(p))).exists():
            raise IntakeError(f"{p}: only one of the data and meta files is there; refusing to overwrite or guess")
    if client is None:
        env = os.environ if env is None else env
        client = _alpaca_client(env)                       # crypto history needs no key; keys are used if set
    build = request_builder or _alpaca_request
    manifest = _read_manifest(folder)

    rec = probe(client, build, now)
    manifest["probe"] = rec
    _write_manifest(folder, manifest)
    if rec["answer"] != "served":
        raise ProbeRefused(_probe_message(rec))

    first = manifest["first_5min_date"]
    if PROBE_SYMBOL not in first:
        try:
            got = _bars_of(client, build(PROBE_SYMBOL, HISTORY_START, CUTOFF, "5Min", 1), PROBE_SYMBOL)
            first[PROBE_SYMBOL] = _utc(got[0].timestamp).date().isoformat() if got else None
        except Exception as e:
            first[PROBE_SYMBOL] = None
            rec["first_date_error_type"] = type(e).__name__
        _write_manifest(folder, manifest)

    for sym in symbols:
        path = path_of(sym, folder)
        if path.exists():                                   # stored earlier: verified, never overwritten
            meta = _meta_for(path)
            load_5min(path)
            manifest["files"][path.name] = _file_record(sym, meta)
            _write_manifest(folder, manifest)
            continue
        rows, notes = _fetch_5min(client, build, sym, start, end)
        if not rows:
            manifest["no_bars"][sym] = f"no bars returned for {start}..{end}"
        else:
            meta = _write_5min(rows, path, sym, notes, now)
            manifest["files"][path.name] = _file_record(sym, meta)
            first.setdefault(sym, meta["first_bar"][:10])
        _write_manifest(folder, manifest)
    return {"probe": rec, "first_5min_date": dict(first), "files": dict(manifest["files"]),
            "no_bars": dict(manifest["no_bars"])}


# ---- past quotes: the measured half spread (reported only) ---------------------------------------------

def _alpaca_quotes_request(symbol, day, limit=QUOTE_LIMIT):  # pragma: no cover - needs alpaca-py
    from alpaca.data.requests import CryptoQuoteRequest
    assert day <= CUTOFF
    start = datetime.combine(day, time(QUOTE_HOUR), tzinfo=timezone.utc)
    return CryptoQuoteRequest(symbol_or_symbols=symbol, start=start, end=start + timedelta(hours=1, seconds=-1),
                              limit=limit)


def sample_days(days, n=QUOTE_SAMPLE_DAYS):
    """`n` days spread evenly over the sorted distinct `days` (first and last included); all of them when fewer."""
    days = sorted(set(days))
    if n < 1:
        raise IntakeError("the sample needs at least one day")
    if len(days) <= n:
        return days
    if n == 1:
        return [days[len(days) // 2]]
    return [days[round(i * (len(days) - 1) / (n - 1))] for i in range(n)]


def _half_spreads_bps(quotes):
    """Half spread in bps of each usable quote (bid over 0, ask not under bid, both finite); the count dropped."""
    out, dropped = [], 0
    for q in quotes:
        try:
            bid, ask = float(q.bid_price), float(q.ask_price)
        except (AttributeError, TypeError, ValueError):
            dropped += 1
            continue
        if not (math.isfinite(bid) and math.isfinite(ask) and bid > 0 and ask >= bid):
            dropped += 1
            continue
        out.append((ask - bid) / 2 / ((ask + bid) / 2) * 10_000)
    return out, dropped


def measure_spread(client, coin_days, request_builder=None, n_days=QUOTE_SAMPLE_DAYS):
    """The measured half spread of each coin from past quotes, a sample of `n_days` of the days it was eligible.

    `coin_days` is {symbol: [dates]}. Returns {"status", "sample_days_asked", "coins": {symbol: record}}; a record is
    {"status": "measured", "median_half_spread_bps", "days_sampled", "days_served", "quotes", "dropped_quotes"}, or
    {"status": "no_quotes", ...} (none served on any sampled day: no number), or {"status": "refused", "error_type"}
    (the client raised: the type only). The status of the whole is "measured" if any coin was, else "no past quotes
    served". A day after 2024-12-02 is refused before any call. Nothing is written and nothing gates."""
    build = request_builder or _alpaca_quotes_request
    coins = {}
    for sym in sorted(coin_days):
        if not isinstance(sym, str) or not _SYMBOL.fullmatch(sym):
            raise IntakeError("symbol: must be <COIN>/USD, capital letters or digits then /USD")
        days = sample_days(coin_days[sym], n_days)
        for d in days:
            if not isinstance(d, date) or isinstance(d, datetime) or d > CUTOFF:
                raise IntakeError(f"quote day {d}: must be a date on or before {CUTOFF} (ADR-0039)")
        coins[sym] = days
    out, medians_ok = {}, 0
    for sym, days in coins.items():
        rec = {"status": "no_quotes", "median_half_spread_bps": None, "days_sampled": len(days), "days_served": 0,
               "quotes": 0, "dropped_quotes": 0}
        per_day = []
        for d in days:
            try:
                res = client.get_crypto_quotes(build(sym, d))
                got = res.data.get(sym, []) if hasattr(res, "data") else res[sym]
            except Exception as e:                       # the type only: a message may echo request details
                rec = {"status": "refused", "error_type": type(e).__name__, "median_half_spread_bps": None,
                       "days_sampled": len(days), "days_served": 0, "quotes": 0, "dropped_quotes": 0}
                per_day = []
                break
            hs, dropped = _half_spreads_bps(got)
            rec["dropped_quotes"] += dropped
            if hs:
                per_day.append(statistics.median(hs))
                rec["quotes"] += len(hs)
        if per_day:
            rec.update(status="measured", median_half_spread_bps=statistics.median(per_day), days_served=len(per_day))
            medians_ok += 1
        out[sym] = rec
    return {"status": "measured" if medians_ok else "no past quotes served", "sample_days_asked": n_days, "coins": out}
