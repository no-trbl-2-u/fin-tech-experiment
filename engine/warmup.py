"""The bars a paper rule needs before its first scored day (plan/26, chunk 26.4, D67).

Pure: dates in, one line or None out. No file, no bars object, no clock. `gap(rule, dates, start)` says whether
the dates of a symbol's bars reach back far enough for `rule` to have a signal on `start`, the first day scored.
Only bars dated before `start` count, and only whole periods the rule reads on that day, as
engine.baselines.history_gap does for the fixed baselines:
- trend: `months` calendar months before the month `start` is in, the first with a bar (TrendSMA reads completed
  month-ends only); tsmom needs one more (the close `months` month-ends earlier).
- trend_weekly: `weeks` ISO weeks before the week `start` is in.
- regime: engine.strategies.RegimeFilter.NEED closes before `start`.
- vol_target: VOL_LOOKBACK + 1 closes in ISO weeks before the week `start` is in (VolTarget reads up to the last
  completed week).
- buyhold: nothing.
A rule with two needs reports the strategy's first. Without enough history the strategy answers cash, which a
forward score would read as a 0.0 return against the benchmark (P3-F); the caller lists the rule as not run instead.
"""
from datetime import timedelta

from engine.strategies import RegimeFilter

VOL_LOOKBACK = 21       # VolTarget's own default look-back, which paper_rules.build uses


def _month(d):
    return d.year * 12 + d.month - 1


def _label(index):
    return f"{index // 12}-{index % 12 + 1:02d}"


def _monday(d):
    return d - timedelta(days=d.weekday())


def _months(sym, first, start, n):
    """The gap line when `first`, the first bar, is later than the month `n` completed months before `start`'s."""
    need = _month(start) - n
    if first is not None and _month(first) <= need:
        return None
    return (f"{sym}: bars too short, {n} completed months before {start.isoformat()[:7]} need a bar in {_label(need)}, "
            f"the first bar is {first.isoformat() if first else 'none'}")


def _weeks(sym, first, start, n):
    need = _monday(start) - timedelta(days=7 * n)           # the Monday of the earliest week the rule reads
    if first is not None and first < need + timedelta(days=7):
        return None
    return (f"{sym}: bars too short, {n} completed weeks before the week of {_monday(start).isoformat()} need a bar "
            f"in the week of {need.isoformat()}, the first bar is {first.isoformat() if first else 'none'}")


def _closes(sym, dates, before, n, unit):
    have = sum(1 for d in dates if d < before)
    return None if have >= n else f"{sym}: bars too short, {have} of {n} {unit}"


def gap(rule, dates, start):
    """None when `dates` (the dates of the rule's symbol's bars) reach back far enough for `rule` on `start`,
    else one line saying what is missing."""
    sym, kind = rule["symbol"], rule["strategy"]
    before = sorted(d for d in dates if d < start)
    first = before[0] if before else None
    out = None
    if kind == "trend":
        out = _months(sym, first, start, rule.get("months", 10))
    elif kind == "tsmom":
        out = _months(sym, first, start, rule.get("months", 12) + 1)
    elif kind == "trend_weekly":
        out = _weeks(sym, first, start, rule.get("weeks", 40))
    elif kind == "regime":
        out = _closes(sym, before, start, RegimeFilter.NEED, f"closes before {start.isoformat()}")
    if out is None and "vol_target" in rule:
        out = _closes(sym, before, _monday(start), VOL_LOOKBACK + 1,
                      f"closes in completed weeks before {start.isoformat()}")
    return out
