"""Synthetic bars for tests. No dependency on the real CSV."""
from datetime import date, timedelta

from engine.data import SessionClock, build_bar

CLOCK = SessionClock(use_calendar=False)   # flat 16:00 New York, deterministic


def _is_session():
    """XNYS session test when exchange_calendars is installed (the CLI uses it), else weekdays."""
    try:
        import exchange_calendars as xcals
        import pandas as pd
    except ImportError:
        return lambda d: d.weekday() < 5
    cal = xcals.get_calendar("XNYS")
    return lambda d: cal.is_session(pd.Timestamp(d))


_SESSION = _is_session()


def weekdays(start, n):
    """n trading sessions from start (XNYS sessions if the calendar is installed)."""
    d, out = start, []
    while len(out) < n:
        if _SESSION(d):
            out.append(d)
        d += timedelta(days=1)
    return out


def make_bars(dates, closes, opens=None, symbol="SPY"):
    opens = opens or closes
    return tuple(build_bar(symbol, d, o, max(o, c) + 1, min(o, c) - 1 if min(o, c) > 1 else min(o, c) * 0.99,
                           c, 1000, CLOCK) for d, o, c in zip(dates, opens, closes))


def monthly_dates(months, start_year=2020):
    """One bar on the 15th and one on the 28th of each month (month-end = the 28th)."""
    out = []
    for m in range(months):
        y, mo = start_year + m // 12, m % 12 + 1
        out += [date(y, mo, 15), date(y, mo, 28)]
    return out


def write_csv(path, dates, closes):
    lines = ["date,open,high,low,close,volume"]
    for d, c in zip(dates, closes):
        lines.append(f"{d.isoformat()},{c},{c + 1},{c - 1},{c},1000")
    path.write_text("\n".join(lines) + "\n")
