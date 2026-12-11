"""The UTC day of the crypto range-breakout test (spec 36, chunk 36.4, A5, D?cdt-rule).

Times are UTC wall-clock `datetime.time` values: a 5-minute bar is named by its start, 00:00 to 23:55 (288 bars). There is
no opening bell and no calendar: every UTC day has the same shape. The range is the first 60, 120 or 240 minutes, the last
trigger bar closes at 23:30, and the 23:55 bar's open ends every trade, so nothing is held past 00:00 UTC.

`day_shape(range_minutes)` is what `sim.simulate_day(..., day_shape=...)` takes in place of the New York day.
"""
from datetime import time
from decimal import ROUND_FLOOR, Decimal

from engine.intraday import sim

SLOT_MINUTES = 5
DAY_START = time(0, 0)
SLOTS_PER_DAY = 288
FLAT = time(23, 55)                    # the bar whose open ends every trade
LAST_TRIGGER_CLOSE = time(23, 30)      # a trigger bar must close at or before this (25 minutes before the flat bar)
RANGE_MINUTES = (60, 120, 240)
SIG_DIGITS = 8                         # a coin at or under $1 is rounded to eight significant digits
VERSIONS = tuple((f"CORB-{m:03d}-{t}R", m, t) for m in RANGE_MINUTES for t in (1, 2))   # the entry's six, in order


class ClockError(ValueError):
    """A time or range the crypto clock refuses."""


def _minutes(t):
    if t.second or t.microsecond:
        raise ClockError(f"{t} is not on the 5-minute grid")
    return t.hour * 60 + t.minute


def _time(minutes):
    return time(minutes // 60, minutes % 60)


def slots():
    """Start times of the day's 5-minute bars: 00:00 to 23:55 (288)."""
    return [_time(m) for m in range(0, 24 * 60, SLOT_MINUTES)]


def slot_index(t):
    """Position (from 0) of the bar that starts at `t`. Off the 5-minute grid: refused."""
    m = _minutes(t)
    if m % SLOT_MINUTES:
        raise ClockError(f"{t} is not on the 5-minute grid")
    return m // SLOT_MINUTES


def range_slots(range_minutes):
    """Start times of the range bars for a range of 60, 120 or 240 minutes."""
    if range_minutes not in RANGE_MINUTES:
        raise ClockError(f"range must be one of {RANGE_MINUTES} minutes, not {range_minutes}")
    return [_time(i * SLOT_MINUTES) for i in range(range_minutes // SLOT_MINUTES)]


def trigger_allowed(bar_start):
    """True when the bar starting at `bar_start` closes at or before 23:30 (the 23:25 bar is the last)."""
    slot_index(bar_start)
    return _minutes(bar_start) + SLOT_MINUTES <= _minutes(LAST_TRIGGER_CLOSE)


def floor_price(x):
    """A price rounded down to the coin's grid: the cent when it is over $1, else eight significant digits.
    `x` is a Decimal (the exact midpoint of the range); returns a float."""
    if x <= 0:
        raise ClockError("price must be positive")
    if x > 1:
        return float(x.quantize(Decimal("0.01"), rounding=ROUND_FLOOR))
    step = Decimal(1).scaleb(x.adjusted() - (SIG_DIGITS - 1))
    return float((x / step).to_integral_value(rounding=ROUND_FLOOR) * step)


def day_shape(range_minutes):
    """The UTC day for `sim.simulate_day`: 288 slots, the range's slots, the 00:00 bar first, flat at 23:55."""
    try:
        rs = range_slots(range_minutes)
    except ClockError as e:
        raise sim.SimError(str(e)) from None
    return sim.DayShape(slots(), rs, DAY_START, FLAT, range_minutes, trigger_allowed, floor_price)
