"""A paired test of a challenger's returns against an incumbent's (plan/21, chunk 21.1).

The statistic is the difference of the two daily Sharpe ratios over the paired standard error of Memmel
(2003, a correction of Jobson and Korkie 1981), one-sided, with the observed correlation of the two series.
It is risk-matched: a challenger that only holds more of the market has the same Sharpe and does not pass.
The level is Bonferroni: alpha / m, `m` the number of challengers tried, which the caller must pass.

Pure functions on lists of daily simple returns on the same sessions, oldest first. Zero risk-free rate and
`mean` / `sd` (sd with n - 1) from engine/overfit.py, as there. Standard library only. Nothing here is read
by the loop's decision step (ADR-0036 stands).

Refs: Memmel (2003), "Performance Hypothesis Testing with the Sharpe Ratio", Finance Letters 1(1).
"""
import math

from engine.overfit import mean, sd

BASIS = "sharpe_difference_paired"
MIN_SESSIONS = 3
SD_REL_FLOOR = 1e-12   # sd at or below this times max(1, |mean|) is float noise on a constant series
MIN_V = 1e-12          # at or below this, V is 0 up to rounding: a copy or a scaled copy of the incumbent
TRADING_DAYS = 252


def paired_test(challenger, incumbent, *, m, alpha=0.05):
    """Test the challenger's Sharpe against the incumbent's on the same sessions.

    Returns a dict (`statistic`, `diff_sharpe_ann`, `p_value` one-sided, `n`, `m`, `passed`, `basis`), or None
    when it cannot judge: different lengths, under 3 sessions, a non-finite return, no spread in either series,
    or Memmel's V at or below 1e-12. A missing answer never passes. `m` has no default."""
    if isinstance(m, bool) or not isinstance(m, int):
        raise TypeError(f"m must be an int (the number of challengers tried), got {m!r}")
    if m < 1:
        raise ValueError(f"m must be at least 1, got {m}")
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not (0 < alpha < 1):
        raise ValueError(f"alpha must be a real number with 0 < alpha < 1, got {alpha!r}")
    n = len(challenger)
    if n != len(incumbent) or n < MIN_SESSIONS:
        return None
    if not all(math.isfinite(x) for x in challenger) or not all(math.isfinite(x) for x in incumbent):
        return None
    if max(challenger) == min(challenger) or max(incumbent) == min(incumbent):
        return None
    sa, sb = sd(challenger), sd(incumbent)
    ma, mb = mean(challenger), mean(incumbent)
    if sa <= SD_REL_FLOOR * max(1.0, abs(ma)) or sb <= SD_REL_FLOOR * max(1.0, abs(mb)):
        return None
    a, b = ma / sa, mb / sb
    cov = sum((x - ma) * (y - mb) for x, y in zip(challenger, incumbent)) / (n - 1)
    r = max(-1.0, min(1.0, cov / (sa * sb)))
    v = 2 - 2 * r + 0.5 * (a * a + b * b - 2 * a * b * r * r)
    if not (v > MIN_V):
        return None
    z = (a - b) / math.sqrt(v / n)
    p = 0.5 * math.erfc(z / math.sqrt(2))     # one-sided, exact in the tail (1 - cdf loses it)
    return {
        "statistic": z,
        "diff_sharpe_ann": (a - b) * math.sqrt(TRADING_DAYS),
        "p_value": p,
        "n": n,
        "m": m,
        "passed": p < alpha / m,
        "basis": BASIS,
    }
