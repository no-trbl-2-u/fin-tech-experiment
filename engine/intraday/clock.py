"""Intraday clock for the opening-range test (spec 29, chunk 29.2, A3).

Times are New York wall-clock `datetime.time` values: a 5-minute bar is named by its start. Slot
arithmetic needs no calendar. Whether a day closes at 1:00 pm comes from `exchange_calendars` (XNYS),
imported only inside the calendar functions; `require_calendar()` is how a run refuses to start
without it (D127).
"""
from collections import namedtuple
from datetime import date, datetime, time, timedelta

SLOT_MINUTES = 5
OPEN = time(9, 30)
REGULAR_CLOSE = time(16, 0)
EARLY_CLOSE = time(13, 0)
CLOSES = (REGULAR_CLOSE, EARLY_CLOSE)
EARLIEST_TRIGGER_CLOSE = time(9, 45)
LATEST_TRIGGER_CLOSE = time(15, 30)     # on a regular day; earlier by the same gap to the close otherwise
RANGE_MINUTES = (5, 15, 30)

DayClock = namedtuple("DayClock", "day close early slots window flat")


class ClockError(ValueError):
    """A time, close or range the clock refuses."""


def _minutes(t):
    if t.second or t.microsecond:
        raise ClockError(f"{t} is not on the 5-minute grid")
    return t.hour * 60 + t.minute


def _time(minutes):
    return time(minutes // 60, minutes % 60)


def _check_close(close):
    if close not in CLOSES:
        raise ClockError(f"close must be 16:00 or 13:00, not {close}")
    return _minutes(close)


def slots(close=REGULAR_CLOSE):
    """Start times of the session's 5-minute bars: 09:30 to 15:55 (78), or to 12:55 (42) on a 1:00 pm close."""
    end = _check_close(close)
    return [_time(m) for m in range(_minutes(OPEN), end, SLOT_MINUTES)]


def slot_index(t, close=REGULAR_CLOSE):
    """Position (from 0) of the bar that starts at `t`. Off the grid, before the open or at or after the close: refused."""
    end = _check_close(close)
    m = _minutes(t)
    if m < _minutes(OPEN) or m >= end:
        raise ClockError(f"{t} is not a bar start on a day closing {close}")
    if (m - _minutes(OPEN)) % SLOT_MINUTES:
        raise ClockError(f"{t} is not on the 5-minute grid")
    return (m - _minutes(OPEN)) // SLOT_MINUTES


def flat_time(close=REGULAR_CLOSE):
    """The bar whose open ends every trade: 15:55, or 12:55 on a 1:00 pm close."""
    return _time(_check_close(close) - SLOT_MINUTES)


def entry_window(close=REGULAR_CLOSE):
    """(earliest, latest) close time of a trigger bar: 09:45 to 15:30, the latest moved earlier by the
    early-close gap (12:30 on a 1:00 pm close)."""
    end = _check_close(close)
    latest = _minutes(LATEST_TRIGGER_CLOSE) - (_minutes(REGULAR_CLOSE) - end)
    return EARLIEST_TRIGGER_CLOSE, _time(latest)


def trigger_allowed(bar_start, close=REGULAR_CLOSE):
    """True when the bar starting at `bar_start` closes inside the entry window (inclusive both ends)."""
    slot_index(bar_start, close)
    bar_close = _minutes(bar_start) + SLOT_MINUTES
    lo, hi = entry_window(close)
    return _minutes(lo) <= bar_close <= _minutes(hi)


def range_slots(range_minutes):
    """Start times of the opening-range bars for a range of 5, 15 or 30 minutes."""
    if range_minutes not in RANGE_MINUTES:
        raise ClockError(f"range must be one of {RANGE_MINUTES} minutes, not {range_minutes}")
    return [_time(_minutes(OPEN) + i * SLOT_MINUTES) for i in range(range_minutes // SLOT_MINUTES)]


def day_clock(day, close=None):
    """Everything the replay needs for one session. `close` is read from the calendar when not given."""
    if close is None:
        close = session_close(day)
    return DayClock(day, close, close == EARLY_CLOSE, slots(close), entry_window(close), flat_time(close))


# ---- calendar (exchange_calendars, XNYS) ----

def _calendar(first, last):
    try:
        import exchange_calendars as xcals
        import pandas as pd
    except ImportError:
        raise ClockError("exchange_calendars is not installed: the intraday run needs it for early closes "
                         "(pip install exchange_calendars)") from None
    try:
        return xcals.get_calendar("XNYS", start=pd.Timestamp(first) - pd.Timedelta(days=7),
                                  end=pd.Timestamp(last) + pd.Timedelta(days=7)), pd
    except Exception as e:  # a date outside the calendar's range: fail closed
        raise ClockError(f"calendar lookup failed for {first}..{last}: {e}") from None


def require_calendar():
    """Raise ClockError unless exchange_calendars can be used. The run calls this before anything else."""
    _calendar(date(2020, 1, 2), date(2020, 1, 3))


def session_close(day):
    """The New York close of session `day`: 16:00 or 13:00. A non-session day, or an odd close: refused."""
    cal, pd = _calendar(day, day)
    ts = pd.Timestamp(day)
    if not cal.is_session(ts):
        raise ClockError(f"{day} is not an XNYS session")
    c = cal.session_close(ts).tz_convert("America/New_York")
    got = time(c.hour, c.minute)
    if got not in CLOSES:
        raise ClockError(f"{day} closes at {got}, which the 5-minute clock does not know")
    return got


def early_closes(first, last):
    """Sessions in [first, last] that close at 1:00 pm, ascending."""
    cal, pd = _calendar(first, last)
    out = []
    for ts in cal.sessions_in_range(pd.Timestamp(first), pd.Timestamp(last)):
        if session_close(ts.date()) == EARLY_CLOSE:
            out.append(ts.date())
    return out
