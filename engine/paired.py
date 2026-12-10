"""A paired test of a challenger's returns against an incumbent's (plan/21, chunk 21.1).

The statistic is the difference of the two daily Sharpe ratios over the paired standard error of Memmel
(2003, a correction of Jobson and Korkie 1981), one-sided, with the observed correlation of the two series.
It is risk-matched: a challenger that only holds more of the market has the same Sharpe and does not pass.
The level is Bonferroni: alpha / m, `m` the number of challengers tried, which the caller must pass.

Pure functions on lists of daily simple returns on the same sessions, oldest first. Zero risk-free rate and
`mean` / `sd` (sd with n - 1) from engine/overfit.py, as there. Standard library only. Nothing here is read
by the loop's decision step (ADR-0036 stands).

Plan/30 (chunk 30.1) adds `min_lead_ann` (a yearly Sharpe lead the challenger must beat: the null is "the lead
is d or less"), `z_bound` (a look boundary from engine/paired_bounds.py decides `passed`) and `t_to_z`.

Refs: Memmel (2003), "Performance Hypothesis Testing with the Sharpe Ratio", Finance Letters 1(1).
"""
import math
from statistics import NormalDist

from engine.overfit import mean, sd

ND = NormalDist()
BASIS = "sharpe_difference_paired"
MIN_SESSIONS = 3
SD_REL_FLOOR = 1e-12   # sd at or below this times max(1, |mean|) is float noise on a constant series
MIN_V = 1e-12          # at or below this, V is 0 up to rounding: a copy or a scaled copy of the incumbent
TRADING_DAYS = 252


def _real(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def paired_test(challenger, incumbent, *, m, alpha=0.05, min_lead_ann=0.0, z_bound=None):
    """Test the challenger's Sharpe against the incumbent's on the same sessions.

    The statistic is (a - b - d / sqrt(252)) / sqrt(V / n), d = `min_lead_ann` (a yearly Sharpe lead, default 0:
    with d above 0 the null is "the lead is d or less"). `passed` is p < alpha / m, or, when `z_bound` is given,
    statistic >= z_bound (then `m` and `alpha` are only reported).

    Returns a dict (`statistic`, `diff_sharpe_ann`, `p_value` one-sided, `n`, `m`, `passed`, `basis`,
    `min_lead_ann`), or None when it cannot judge: different lengths, under 3 sessions, a non-finite return,
    no spread in either series, or Memmel's V at or below 1e-12. A missing answer never passes. `m` has no
    default."""
    if isinstance(m, bool) or not isinstance(m, int):
        raise TypeError(f"m must be an int (the number of challengers tried), got {m!r}")
    if m < 1:
        raise ValueError(f"m must be at least 1, got {m}")
    if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not (0 < alpha < 1):
        raise ValueError(f"alpha must be a real number with 0 < alpha < 1, got {alpha!r}")
    if not _real(min_lead_ann) or not math.isfinite(min_lead_ann) or min_lead_ann < 0:
        raise ValueError(f"min_lead_ann must be a finite real number, 0 or more, got {min_lead_ann!r}")
    if z_bound is not None and (not _real(z_bound) or math.isnan(z_bound)):
        raise ValueError(f"z_bound must be None or a real number, got {z_bound!r}")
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
    z = (a - b - min_lead_ann / math.sqrt(TRADING_DAYS)) / math.sqrt(v / n)
    p = 0.5 * math.erfc(z / math.sqrt(2))     # one-sided, exact in the tail (1 - cdf loses it)
    return {
        "statistic": z,
        "diff_sharpe_ann": (a - b) * math.sqrt(TRADING_DAYS),
        "p_value": p,
        "n": n,
        "m": m,
        "passed": (z >= z_bound) if z_bound is not None else (p < alpha / m),
        "basis": BASIS,
        "min_lead_ann": float(min_lead_ann),
    }


def _betacf(a, b, x):
    """Continued fraction of the incomplete beta function (modified Lentz)."""
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for i in range(1, 200000):
        i2 = 2 * i
        aa = i * (b - i) * x / ((qam + i2) * (a + i2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + i) * (qab + i) * x / ((a + i2) * (qap + i2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-16:
            return h
    return h


def _betainc(a, b, x):
    """Regularised incomplete beta I_x(a, b), 0 <= x <= 1."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(lbeta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - front * _betacf(b, a, 1.0 - x) / b


def t_to_z(t, df):
    """The z whose one-sided upper normal tail equals Student's t upper tail at `t` with `df` degrees of freedom.

    The tail is q = 0.5 I_{df/(df+t^2)}(df/2, 1/2) for t >= 0 and 1 - that for t < 0; z = -inv_cdf(q), read from
    the tail so the far tail keeps its precision. q of 0 gives inf, q of 1 gives -inf. Deterministic."""
    if not _real(t) or math.isnan(t):
        raise ValueError(f"t must be a real number, got {t!r}")
    if not _real(df) or not (df > 0) or not math.isfinite(df):
        raise ValueError(f"df must be a positive finite number, got {df!r}")
    if t == 0:
        return 0.0
    if math.isinf(t):
        return math.inf if t > 0 else -math.inf
    x = df / (df + t * t)
    if x <= 0.0:                      # t * t overflowed
        tail = 0.0
    else:
        tail = 0.5 * _betainc(df / 2.0, 0.5, x)
    q = tail if t > 0 else 1.0 - tail
    if q <= 0.0:
        return math.inf
    if q >= 1.0:
        return -math.inf
    return -ND.inv_cdf(q)
