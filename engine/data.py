"""Data layer with a clock gate (ADR-0008 / ROADMAP build order step 4).

Bar: one daily bar with a `known_at` stamp (when the whole bar became public).
load_bars_csv(path): validated load (ascending, no duplicates, positive prices).
ClockGate(bars): given a simulated "now", returns only bars with known_at <= now.
Strategy code gets data only through the gate; asking for a future bar raises.

Judgement calls (documented):
- A daily bar is known at that day's regular close, 16:00 America/New_York.
- SessionClock uses exchange_calendars (XNYS) when installed, so early closes
  (13:00) are right and a bar dated on a non-session day is an error. Without it
  the fallback is a flat 16:00 on every date. On an early-close day that stamps the
  bar LATER than reality, which can hide data but never leak it (safe direction).
  The fallback does not know holidays, so it cannot reject a bar on one.
- Naive datetimes are refused everywhere: `now` must be timezone-aware.
- Crypto (ADR-0023 D10, daily): SessionClock(asset_class="crypto") is a 24/7 calendar.
  Every calendar date is a session (weekends and holidays included) and a daily bar is
  taken to cover 00:00-24:00 UTC of its date, so it is known at 00:00 UTC of the NEXT
  day. This is a choice: Alpaca's crypto daily-bar boundary was not verified here, so
  the UTC-midnight rule is an assumption to check against fetched data. known_at is
  therefore strictly ascending, and a backtest fills the next bar at its open, which is
  that same instant (no lookahead: the signal used only the finished bar).
"""
import bisect
import csv
import json
import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
COLUMNS = ("date", "open", "high", "low", "close", "volume")


class DataError(Exception):
    pass


class LookaheadError(DataError):
    """Raised when code asks for data that is not yet known at the simulated time."""


@dataclass(frozen=True)
class Bar:
    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float
    known_at: datetime  # timezone-aware UTC


ASSET_CLASSES = ("us_equity", "crypto")


class SessionClock:
    """Maps a session date to the instant its bar is known (the close).

    asset_class "us_equity" (default): XNYS close. "crypto": 24/7, known at 00:00 UTC of
    the next day."""

    def __init__(self, first=None, last=None, use_calendar=True, asset_class="us_equity"):
        if asset_class not in ASSET_CLASSES:
            raise DataError(f"asset_class must be one of {ASSET_CLASSES}")
        self.asset_class = asset_class
        self._cal = None
        if use_calendar and asset_class == "us_equity":
            try:
                import exchange_calendars as xcals
                import pandas as pd
            except ImportError:
                xcals = None
            if xcals is not None:
                lo = pd.Timestamp(first or date(2000, 1, 1)) - pd.Timedelta(days=7)
                hi = pd.Timestamp(last or date.today()) + pd.Timedelta(days=7)
                self._cal = xcals.get_calendar("XNYS", start=lo, end=hi)
                self._pd = pd

    @property
    def uses_calendar(self):
        return self._cal is not None

    def sessions(self, first, last):
        """Dates in [first, last] on which a daily bar is expected: every day for crypto, XNYS sessions
        with the calendar, else every weekday (holidays then look missing; see uses_calendar)."""
        if self.asset_class == "crypto":
            return [first + timedelta(days=i) for i in range((last - first).days + 1)]
        if self._cal is not None:
            idx = self._cal.sessions_in_range(self._pd.Timestamp(first), self._pd.Timestamp(last))
            return [t.date() for t in idx]
        return [first + timedelta(days=i) for i in range((last - first).days + 1)
                if (first + timedelta(days=i)).weekday() < 5]

    def close(self, d):
        if self.asset_class == "crypto":
            return datetime.combine(d + timedelta(days=1), time(0, 0), tzinfo=timezone.utc)
        if self._cal is not None:
            ts = self._pd.Timestamp(d)
            try:
                if not self._cal.is_session(ts):
                    raise DataError(f"{d} is not an XNYS session")
                return self._cal.session_close(ts).to_pydatetime().astimezone(timezone.utc)
            except DataError:
                raise
            except Exception as e:  # date outside calendar range etc.: fail closed
                raise DataError(f"calendar lookup failed for {d}: {e}")
        return datetime.combine(d, time(16, 0), tzinfo=NY).astimezone(timezone.utc)

    def next_session(self, d):
        """The next trading session after d. With the calendar, the next XNYS session (skips weekends
        and holidays). Without it, the next weekday (misses a holiday on the last weekday of a week or
        month). Crypto: the next day."""
        if self.asset_class == "crypto":
            return d + timedelta(days=1)
        if self._cal is not None:
            try:
                return self._cal.next_session(self._pd.Timestamp(d)).date()
            except Exception as e:  # date outside calendar range: fail closed
                raise DataError(f"calendar lookup failed for {d}: {e}")
        n = d + timedelta(days=1)
        while n.weekday() >= 5:
            n += timedelta(days=1)
        return n


def build_bar(symbol, d, o, h, l, c, v, clock):
    return Bar(symbol, d, float(o), float(h), float(l), float(c), float(v), clock.close(d))


def _pos(x):
    return isinstance(x, float) and math.isfinite(x) and x > 0


def validate_bars(bars):
    """Raise DataError unless bars are strictly ascending by date with positive prices."""
    prev = None
    for b in bars:
        for name in ("open", "high", "low", "close"):
            if not _pos(getattr(b, name)):
                raise DataError(f"{b.date}: {name} must be a positive finite number")
        if b.high < b.low:
            raise DataError(f"{b.date}: high {b.high:g} is below low {b.low:g}")
        v = b.volume
        if not (isinstance(v, float) and math.isfinite(v) and v >= 0):
            raise DataError(f"{b.date}: volume must be a non-negative finite number")
        if prev is not None:
            if b.date == prev.date:
                raise DataError(f"duplicate date {b.date}")
            if b.date < prev.date:
                raise DataError(f"dates not ascending: {prev.date} then {b.date}")
        prev = b
    return bars


BAR_ADJUSTMENTS = ("raw", "split", "dividend", "all")      # alpaca-py's Adjustment values; engine.fetch.ADJUSTMENTS


def bars_adjustment(path):
    """How a bars file's prices are adjusted, from its sibling `<name>.meta.json` (written by engine.fetch):
    one of BAR_ADJUSTMENTS, or None for unknown. No meta, a meta that cannot be read or is not an object, and
    an `adjustment` that is missing or not one of the four values are all unknown, never a guess (26.19, D83).
    A crypto file is unknown too: the crypto client takes no adjustment, so its meta's value says nothing."""
    p = str(path)
    try:
        with open((p[:-4] if p.endswith(".csv") else p) + ".meta.json", encoding="utf-8") as f:
            meta = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(meta, dict) or meta.get("asset_class") == "crypto":
        return None
    adj = meta.get("adjustment")
    return adj if isinstance(adj, str) and adj in BAR_ADJUSTMENTS else None


def check_one_adjustment(paths):
    """Refuse a run whose bars files hold two known, different adjustments, naming the files (26.19, A43).

    A file with no meta is unknown and is left out of the comparison: it loads. Returns the one known
    adjustment, or None when no file has one. Reads only the meta files."""
    known = {}
    for path in paths:
        adj = bars_adjustment(path)
        if adj is not None:
            known.setdefault(str(path), adj)
    if len(set(known.values())) > 1:
        by = {}
        for path, adj in known.items():
            by.setdefault(adj, []).append(path)
        raise DataError("bars files of one run must share one price adjustment, but they mix: "
                        + "; ".join(f"{adj!r}: {', '.join(ps)}" for adj, ps in by.items()))
    return next(iter(known.values()), None)


def load_bars_csv(path, symbol="SPY", clock=None, asset_class="us_equity"):
    """Load daily bars from CSV (date,open,high,low,close,volume). Fail closed.

    Not clamped: the forward path uses this. It refuses the sealed holdout file (ADR-0039)."""
    from engine import holdout
    try:
        holdout.refuse_sealed(path)
    except holdout.HoldoutError as e:
        raise DataError(str(e))
    rows = []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            names = None if reader.fieldnames is None else [c.strip() for c in reader.fieldnames]
            if names != list(COLUMNS):
                if names is not None and [c.lower() for c in names] == list(COLUMNS):
                    raise DataError(f"header names must be lower case: {','.join(COLUMNS)}, not {','.join(names)}")
                raise DataError(f"header must be exactly {','.join(COLUMNS)}")
            for n, r in enumerate(reader, start=2):
                try:
                    d = date.fromisoformat(r["date"].strip())
                    nums = [float(r[k]) for k in COLUMNS[1:]]
                except (ValueError, TypeError, AttributeError, KeyError) as e:
                    raise DataError(f"line {n}: unparseable row ({e})")
                if nums[1] < nums[2]:          # columns: open, high, low, close, volume
                    raise DataError(f"line {n}: {d}: high {nums[1]:g} is below low {nums[2]:g}")
                rows.append((d, nums))
    except OSError as e:
        raise DataError(f"cannot read {path}: {e}")
    if not rows:
        raise DataError("no rows")
    clock = clock or SessionClock(rows[0][0], rows[-1][0], asset_class=asset_class)
    bars = [build_bar(symbol, d, *nums, clock) for d, nums in rows]
    return tuple(validate_bars(bars))


def load_tuning_bars(path, symbol="SPY", clock=None, asset_class="us_equity"):
    """The loader for a backtest, a grid or an analysis (ADR-0039): `load_bars_csv` clamped at
    engine.holdout.TUNING_END (2024-12-02). No bar after that date is ever returned. Refuses the sealed
    holdout file and the forward bars folder (`data/forward/` is never a tuning input)."""
    from engine import holdout
    if holdout.is_forward_path(path):
        raise DataError(f"{path} is forward data: never a tuning or backtest input")
    bars = holdout.clamp(load_bars_csv(path, symbol=symbol, clock=clock, asset_class=asset_class))
    if not bars:
        raise DataError(f"{path}: no bar on or before {holdout.TUNING_END}")
    return bars


RATE_COLUMNS = ("date", "rf")
MAX_DAILY_RATE = 0.01          # 1% a day is not a T-bill rate: a percent column read as a decimal, fail closed


def load_rate_csv(path):
    """A daily risk-free rate file (`date,rf`, rf a simple daily return as a decimal, e.g. data/long/rf_daily.csv)
    as {date: rate}, for cash at the risk-free rate (plan/18 chunk 18.11). Clamped like load_tuning_bars: no date
    after engine.holdout.TUNING_END is returned, the sealed file and data/forward/ are refused. Fails closed."""
    from engine import holdout
    if holdout.is_forward_path(path):
        raise DataError(f"{path} is forward data: never a tuning or backtest input")
    try:
        holdout.refuse_sealed(path)
    except holdout.HoldoutError as e:
        raise DataError(str(e))
    out, prev = {}, None
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None or [c.strip().lower() for c in reader.fieldnames] != list(RATE_COLUMNS):
                raise DataError(f"header must be exactly {','.join(RATE_COLUMNS)}")
            for n, r in enumerate(reader, start=2):
                try:
                    d, x = date.fromisoformat(r["date"].strip()), float(r["rf"])
                except (ValueError, TypeError, AttributeError, KeyError) as e:
                    raise DataError(f"line {n}: unparseable row ({e})")
                if not (math.isfinite(x) and abs(x) < MAX_DAILY_RATE):
                    raise DataError(f"line {n}: {x!r} is not a daily rate (|rf| < {MAX_DAILY_RATE})")
                if prev is not None and d <= prev:
                    raise DataError(f"line {n}: dates must be strictly ascending ({prev} then {d})")
                prev = d
                if d <= holdout.TUNING_END:
                    out[d] = x
    except OSError as e:
        raise DataError(f"cannot read {path}: {e}")
    if not out:
        raise DataError(f"{path}: no rate on or before {holdout.TUNING_END}")
    return out


def _aware(now):
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise DataError("simulated now must be a timezone-aware datetime")
    return now


class ClockGate:
    """The only door strategy code may use to see bars."""

    def __init__(self, bars):
        self._bars = tuple(validate_bars(list(bars)))
        self._known = [b.known_at for b in self._bars]
        if any(self._known[i] >= self._known[i + 1] for i in range(len(self._known) - 1)):
            raise DataError("known_at must be strictly ascending")

    def visible(self, now):
        """Bars with known_at <= now, oldest first."""
        n = bisect.bisect_right(self._known, _aware(now))
        return self._bars[:n]

    def latest(self, now):
        v = self.visible(now)
        return v[-1] if v else None

    def bar_on(self, d, now):
        """The bar for date d, or LookaheadError if it is not yet known at `now`."""
        for b in self._bars:
            if b.date == d:
                if b.known_at > _aware(now):
                    raise LookaheadError(f"bar {d} is known at {b.known_at}, after {now}")
                return b
        raise DataError(f"no bar for {d}")
