"""The morning scan for the opening-range test (spec 29, chunk 29.4, A6, A7; D115, D116).

scan_day(day, symbols, data, blocked) -> the day's picks (at most 3), a list of Pick, same for all six versions.

Stage 1, before the open, from daily bars that end on the prior session: at least 20 prior daily bars, prior
close at least $5, median over the 20 prior sessions of close x volume at least $1,000,000, gap (today's daily
open over the prior close, minus 1) above 0; the 20 largest gaps, ties A to Z.
Stage 2, at 09:35, from the 09:30 bar of each of those 20: drop a name with no 09:30 bar; gap again from that
bar's open and drop a name whose gap is zero or below (counted, the slot is not refilled); relative volume =
that bar's volume over one 78th of the 20-session mean daily volume (D?hd-relvol-denominator: not the mean of the
prior 5-minute bars, which the scan may not read); rank by
gap and by relative volume (largest first), sum the ranks, lowest wins; ties by larger gap, then A to Z; the
top 3. Blocked symbols (the limits file's list and governor.ALWAYS_BLOCKED) are never taken.

No look-ahead (A7). The scan reads data only through a reader with three methods:
  daily_prior(symbol, day)  -> daily rows dated before `day`
  day_open(symbol, day)     -> the day's daily open (a number) or None; nothing else of that day's daily bar
  opening_bar(symbol, day)  -> the 09:30 bar of `day`, or None
No other 5-minute bar exists for the scan. A reader that hands over a row dated on or after `day`, or any bar
other than the 09:30 bar of `day` (so any bar at or after 09:35, or of a later day), is refused with ScanError.
Pure code: no network, no files except the read-only limits list in blocked_from_limits.
"""
from collections import namedtuple
from datetime import date, datetime, time
from statistics import median

from engine import governor, holdout

HISTORY = 20                 # prior sessions for the floors and the volume average
MIN_PRICE = 5.0
MIN_MEDIAN_DOLLAR_VOLUME = 1_000_000.0
STAGE1_KEEP = 20
TOP = 3
BARS_PER_DAY = 78            # a regular session's 5-minute bars: the size of an average bar is adv / 78
SCAN_TIME = time(9, 35)
OPENING_BAR = time(9, 30)

Pick = namedtuple("Pick", "symbol gap rel_volume gap_rank rel_volume_rank score")
Stage1 = namedtuple("Stage1", "symbols dropped info")        # info: symbol -> (stage-1 gap, avg daily volume)
Stage2 = namedtuple("Stage2", "picks dropped")               # picks: every ranked Pick, best first; dropped: counts


class ScanError(ValueError):
    """A request the scan refuses, or a reader that handed it data it must not see."""


class ScanData:
    """In-memory reader: daily rows per symbol (ascending) and 5-minute bars per symbol. It hands out only what the
    scan may see, whatever it holds."""

    def __init__(self, daily, bars5):
        self.daily, self.bars5 = daily, bars5

    def daily_prior(self, symbol, day):
        return [r for r in self.daily.get(symbol, []) if r.date < day]

    def day_open(self, symbol, day):
        for r in self.daily.get(symbol, []):
            if r.date == day:
                return r.open
        return None

    def opening_bar(self, symbol, day):
        want = datetime.combine(day, OPENING_BAR)
        for b in self.bars5.get(symbol, []):
            if b.dt == want:
                return b
        return None


def blocked_from_limits(path):
    """The blocked symbols of the limits file (read only), as the governor reads it."""
    return list(governor.load_limits(path)["blocked_symbols"])


def _check_request(day, top):
    if not isinstance(day, date) or isinstance(day, datetime):
        raise ScanError("day must be a date")
    if day > holdout.TUNING_END:
        raise ScanError(f"{day} is after {holdout.TUNING_END}: no scan on a sealed day")
    if isinstance(top, bool) or not isinstance(top, int) or top < 1:
        raise ScanError("top must be a positive integer")


def _blocked_set(blocked):
    return {governor._key(s) for s in blocked} | set(governor.ALWAYS_BLOCKED)


def _prior(data, symbol, day):
    rows = sorted(data.daily_prior(symbol, day), key=lambda r: r.date)
    if rows and rows[-1].date >= day:
        raise ScanError(f"{symbol}: the reader handed a daily row dated {rows[-1].date}, on or after {day}")
    return rows[-HISTORY:]


def stage1(day, symbols, data, blocked, top=TOP):
    """Stage 1: floors, gap above 0, the 20 largest gaps. Returns Stage1(symbols, dropped counts, info)."""
    _check_request(day, top)
    barred = _blocked_set(blocked)
    dropped = {"blocked": 0, "history": 0, "price": 0, "dollar_volume": 0, "no_open": 0, "gap": 0}
    kept = []
    for sym in sorted(set(symbols)):
        if governor._key(sym) in barred:
            dropped["blocked"] += 1
            continue
        rows = _prior(data, sym, day)
        if len(rows) < HISTORY:
            dropped["history"] += 1
            continue
        prior_close = rows[-1].close
        if prior_close < MIN_PRICE:
            dropped["price"] += 1
            continue
        if median(r.close * r.volume for r in rows) < MIN_MEDIAN_DOLLAR_VOLUME:
            dropped["dollar_volume"] += 1
            continue
        op = data.day_open(sym, day)
        if not isinstance(op, (int, float)) or isinstance(op, bool) or not op > 0:
            dropped["no_open"] += 1
            continue
        gap = op / prior_close - 1
        if not gap > 0:
            dropped["gap"] += 1
            continue
        kept.append((sym, gap, sum(r.volume for r in rows) / HISTORY))
    kept.sort(key=lambda k: (-k[1], k[0]))
    kept = kept[:STAGE1_KEEP]
    return Stage1([k[0] for k in kept], dropped, {k[0]: (k[1], k[2]) for k in kept})


def _opening_bar(data, symbol, day):
    bar = data.opening_bar(symbol, day)
    if bar is None:
        return None
    if bar.dt != datetime.combine(day, OPENING_BAR):
        raise ScanError(f"{symbol}: the reader handed a bar at {bar.dt}; the scan may see only the 09:30 bar of "
                        f"{day}, nothing at or after {SCAN_TIME.strftime('%H:%M')}")
    return bar


def stage2(day, symbols, data, blocked, top=TOP):
    """Stage 2 for every stage-1 name: Stage2(picks, dropped). A name with no 09:30 bar, a 09:30 open at or below
    the prior close (gap zero or below) or no volume average is dropped and counted; its slot is not refilled."""
    s1 = stage1(day, symbols, data, blocked, top)
    dropped = {"no_bar": 0, "gap": 0, "no_volume": 0}
    rows = []
    for sym in s1.symbols:
        bar = _opening_bar(data, sym, day)
        if bar is None:
            dropped["no_bar"] += 1
            continue
        prior_close = _prior(data, sym, day)[-1].close
        adv = s1.info[sym][1]
        if not adv > 0:
            dropped["no_volume"] += 1
            continue
        gap = bar.open / prior_close - 1
        if not gap > 0:
            dropped["gap"] += 1
            continue
        rows.append((sym, gap, bar.volume / (adv / BARS_PER_DAY)))
    by_gap = sorted(rows, key=lambda r: (-r[1], r[0]))
    by_vol = sorted(rows, key=lambda r: (-r[2], -r[1], r[0]))
    gap_rank = {r[0]: i for i, r in enumerate(by_gap, 1)}
    vol_rank = {r[0]: i for i, r in enumerate(by_vol, 1)}
    picks = [Pick(sym, gap, rv, gap_rank[sym], vol_rank[sym], gap_rank[sym] + vol_rank[sym]) for sym, gap, rv in rows]
    picks.sort(key=lambda p: (p.score, -p.gap, p.symbol))
    return Stage2(picks, dropped)


def score_all(day, symbols, data, blocked, top=TOP):
    """Stage 2 for every stage-1 name that survives it: all Pick rows, best first (not cut to `top`)."""
    return stage2(day, symbols, data, blocked, top).picks


def scan_day(day, symbols, data, blocked, top=TOP):
    """The day's list: at most `top` (3) Pick, best first. `blocked` is required: pass the limits file's list."""
    return score_all(day, symbols, data, blocked, top)[:top]
