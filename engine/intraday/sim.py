"""The opening-range replay for one stock-day (spec 29, chunk 29.5, A8, A9, D120).

Pure code: made-up or stored 5-minute bars in, one trade or one counted skip out. No costs, sizing or
governor here (29.6). Bars are a dict of bar start time (New York `datetime.time`, on the 5-minute grid) to
`Bar`; a slot with no key is a missing bar and fills nothing.

The rule (docs/experiments/intraday-orb-test-2026-12-08.md): the range is the first 5, 15 or 30 minutes; the
trigger is the first bar after it that closes above the range high and closes inside the entry window; entry
is the next bar's open; the stop is the range midpoint rounded down to the cent; the target is entry plus
T x (entry - stop). One trade per stock per day: a trigger that cannot trade ends the day for that stock.

Defaults taken where the spec is silent: a missing entry bar ends the day with no trade (counted); the entry
bar's own high and low count towards the stop and target; at the flat bar only its open is used.
"""
import math
from collections import Counter, namedtuple
from decimal import ROUND_FLOOR, Decimal

from engine.intraday import clock

Bar = namedtuple("Bar", "open high low close")
Trade = namedtuple("Trade", "entry_time entry stop target exit_time exit outcome")
DayResult = namedtuple("DayResult", "trade skip")

TARGET_RS = (1, 2)
MIN_STOP_FRACTION = Decimal("0.0005")         # a stop closer than 0.05% of the entry price is not traded

# outcomes
STOP, TARGET, GAP_STOP, FLAT, FLAT_MISSING_BAR = "stop", "target", "gap_stop", "flat", "flat_missing_bar"
OUTCOMES = (TARGET, STOP, GAP_STOP, FLAT, FLAT_MISSING_BAR)
# skips (a day with no trade for the stock; each is counted)
NO_OPEN_BAR = "no_open_bar"
RANGE_BAR_MISSING = "range_bar_missing"
NO_TRIGGER = "no_trigger"
ENTRY_BAR_MISSING = "entry_bar_missing"
ENTRY_AT_OR_BELOW_STOP = "entry_at_or_below_stop"
STOP_TOO_TIGHT = "stop_too_tight"
SKIPS = (NO_OPEN_BAR, RANGE_BAR_MISSING, NO_TRIGGER, ENTRY_BAR_MISSING, ENTRY_AT_OR_BELOW_STOP, STOP_TOO_TIGHT)


class SimError(ValueError):
    """Bad bars or settings. Nothing is simulated."""


def _check_bars(bars, close):
    valid = set(clock.slots(close))
    for slot, b in bars.items():
        if slot not in valid:
            raise SimError(f"bar {slot} is not a 5-minute slot of a day closing {close}")
        if not isinstance(b, Bar) or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in b):
            raise SimError(f"bar {slot}: not four finite numbers")
        if min(b) <= 0:
            raise SimError(f"bar {slot}: prices must be positive")
        if b.high < max(b.open, b.close, b.low) or b.low > min(b.open, b.close, b.high):
            raise SimError(f"bar {slot}: high and low do not hold the open and close")


def _dec(x):
    return Decimal(repr(x))                              # the price as written, not its binary expansion


def _floor_cent(x):
    return float(x.quantize(Decimal("0.01"), rounding=ROUND_FLOOR))


def simulate_day(bars, close, range_minutes, target_r):
    """Replay one stock on one session. Returns DayResult(trade, skip): exactly one of the two is not None."""
    if target_r not in TARGET_RS:
        raise SimError(f"target must be one of {TARGET_RS} R, not {target_r}")
    try:
        range_slots = clock.range_slots(range_minutes)
        slots = clock.slots(close)
    except clock.ClockError as e:
        raise SimError(str(e)) from None
    _check_bars(bars, close)

    if clock.OPEN not in bars:
        return DayResult(None, NO_OPEN_BAR)
    if any(s not in bars for s in range_slots):
        return DayResult(None, RANGE_BAR_MISSING)
    high = max(bars[s].high for s in range_slots)
    low = min(bars[s].low for s in range_slots)
    stop = _floor_cent((_dec(high) + _dec(low)) / 2)      # exact midpoint, then floor

    after = slots[len(range_slots):]
    for i, slot in enumerate(after):
        b = bars.get(slot)
        if b is None or not clock.trigger_allowed(slot, close) or not b.close > high:
            continue
        # the first qualifying bar is the only trigger: whatever happens next, the stock is done for the day
        if i + 1 >= len(after):
            return DayResult(None, ENTRY_BAR_MISSING)
        entry_slot = after[i + 1]
        eb = bars.get(entry_slot)
        if eb is None:
            return DayResult(None, ENTRY_BAR_MISSING)
        entry = eb.open
        if _dec(entry) <= _dec(stop):
            return DayResult(None, ENTRY_AT_OR_BELOW_STOP)
        if _dec(entry) - _dec(stop) < MIN_STOP_FRACTION * _dec(entry):
            return DayResult(None, STOP_TOO_TIGHT)
        target = entry + target_r * (entry - stop)
        return DayResult(_exit(bars, slots, close, entry_slot, entry, stop, target), None)
    return DayResult(None, NO_TRIGGER)


def _exit(bars, slots, close, entry_slot, entry, stop, target):
    flat = clock.flat_time(close)
    last_close = None
    for slot in slots[slots.index(entry_slot):]:
        b = bars.get(slot)
        if slot == flat:
            if b is None:
                return Trade(entry_slot, entry, stop, target, *last_close, FLAT_MISSING_BAR)
            if b.open <= stop:
                return Trade(entry_slot, entry, stop, target, slot, b.open, GAP_STOP if b.open < stop else STOP)
            if b.open >= target:
                return Trade(entry_slot, entry, stop, target, slot, target, TARGET)
            return Trade(entry_slot, entry, stop, target, slot, b.open, FLAT)
        if b is None:
            continue                                     # a missing bar fills nothing
        if b.open < stop:
            return Trade(entry_slot, entry, stop, target, slot, b.open, GAP_STOP)
        if b.low <= stop:                                # stop first when one bar holds both
            return Trade(entry_slot, entry, stop, target, slot, stop, STOP)
        if b.open >= target or b.high >= target:
            return Trade(entry_slot, entry, stop, target, slot, target, TARGET)
        last_close = (slot, b.close)
    raise SimError("no flat bar reached")                 # unreachable: the flat slot ends the loop


def tally(results):
    """Counts of trades and of each skip reason over DayResults, every key present."""
    c = Counter({k: 0 for k in SKIPS})
    c["trades"] = 0
    for r in results:
        if r.trade is not None:
            c["trades"] += 1
        else:
            c[r.skip] += 1
    return dict(c)
