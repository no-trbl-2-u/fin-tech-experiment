"""Performance numbers computed by us (standard library only).

An equity curve is a list of (date, equity) pairs or objects with .date/.equity.
- total_return: last / first - 1.
- cagr: (last / first) ** (365.25 / calendar days) - 1.
- max_drawdown: largest peak-to-trough fall, as a positive fraction (0.25 = 25%).
- volatility: sample standard deviation of simple daily returns * sqrt(periods_per_year);
  252 by default, 365 for crypto (bars on every calendar day).
compare() needs both curves to cover IDENTICAL dates, else it raises. It reports
numbers and differences only; "about equal" and "clearly smaller" (ADR-0007) are set
in the charter, so no pass/fail is judged here.
benchmark_curve builds a frictionless buy-and-hold of the benchmark's closes.
"""
import math
from datetime import date

TRADING_DAYS = 252


class MetricsError(Exception):
    pass


def _good_equity(e):
    return isinstance(e, (int, float)) and not isinstance(e, bool) and math.isfinite(e) and e > 0


def _pairs(curve):
    out = []
    for p in curve:
        d, e = (p.date, p.equity) if hasattr(p, "equity") else p
        if not out and isinstance(d, date) and not _good_equity(e):
            raise MetricsError(f"start equity must be a positive finite number, got {e!r}")
        if not isinstance(d, date) or not _good_equity(e):
            raise MetricsError("bad equity point")
        out.append((d, float(e)))
    if len(out) < 2:
        raise MetricsError("need at least two points")
    if any(out[i][0] >= out[i + 1][0] for i in range(len(out) - 1)):
        raise MetricsError("dates must be strictly ascending")
    return out


def max_drawdown(values):
    peak, worst = values[0], 0.0
    for v in values:
        if v > peak:                # what max(peak, v) picks, without the call
            peak = v
        d = (peak - v) / peak
        if d > worst:
            worst = d
    return worst


def compute(curve, periods_per_year=TRADING_DAYS):
    pts = _pairs(curve)
    vals = [e for _, e in pts]
    days = (pts[-1][0] - pts[0][0]).days
    total = vals[-1] / vals[0] - 1
    rets = [vals[i + 1] / vals[i] - 1 for i in range(len(vals) - 1)]
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / (len(rets) - 1) if len(rets) > 1 else 0.0
    return {"start": pts[0][0].isoformat(), "end": pts[-1][0].isoformat(), "days": days,
            "start_equity": vals[0], "end_equity": vals[-1],
            "total_return": total,
            "cagr": (vals[-1] / vals[0]) ** (365.25 / days) - 1 if days > 0 else None,
            "max_drawdown": max_drawdown(vals),
            "volatility": math.sqrt(var) * math.sqrt(periods_per_year)}


def benchmark_curve(bars, dates, capital):
    """Buy the benchmark at the first date's close and hold; no costs."""
    if not _good_equity(capital):
        raise MetricsError(f"start equity must be a positive finite number, got {capital!r}")
    close = {b.date: b.close for b in bars}
    try:
        base = close[dates[0]]
        return [(d, capital * close[d] / base) for d in dates]
    except KeyError as e:
        raise MetricsError(f"benchmark has no bar for {e}")


def compare(strategy_curve, benchmark_curve, periods_per_year=TRADING_DAYS):
    s, b = _pairs(strategy_curve), _pairs(benchmark_curve)
    if [d for d, _ in s] != [d for d, _ in b]:
        raise MetricsError("curves must cover identical dates")
    ms, mb = compute(s, periods_per_year), compute(b, periods_per_year)
    keys = ("total_return", "cagr", "max_drawdown", "volatility")
    return {"strategy": ms, "benchmark": mb,
            "difference": {k: ms[k] - mb[k] for k in keys if ms[k] is not None and mb[k] is not None}}


def after_tax_return(start_equity, end_equity, realised_pnl, tax_rate):
    """ADR-0025: reports-only after-tax total return. Tax is charged on net realised gains
    at `tax_rate`; open positions are untaxed (the same rule applies to the benchmark,
    which never sells). Losses give no credit. Never touches cash or the gate."""
    if not 0 <= tax_rate <= 1:
        raise MetricsError("tax_rate must be between 0 and 1")
    if not _good_equity(start_equity):
        raise MetricsError(f"start_equity must be a positive finite number, got {start_equity!r}")
    return (end_equity - tax_rate * max(0.0, realised_pnl)) / start_equity - 1


# ---- loss-spike basket (ADR-0035; plan spec 18, chunk 18.3) ------------------------------------------------
# Every figure is from the curve's daily (per-point) returns. Losses are positive numbers.
# - cvar95: the mean of the worst 5% of daily returns, as a loss (k = ceil(5% of the days), at least 1).
# - cvar95_21d: the same on overlapping 21-session returns (the "rolling 21-day CVaR95").
# - ulcer: square root of the mean squared drawdown from the running peak, as a fraction (0.05 = 5%).
# - worst_21d: the lowest 21-session return (a return: -0.12 is a 12% fall).
# - time_under_water: the longest run of points below the running peak, in sessions.
# - calmar: CAGR / max drawdown (None when there is no drawdown).
# The 21-session figures are None when the curve has 21 points or fewer.

CVAR_LEVEL = 0.95
SPIKE_WINDOW = 21
BASKET = ("cvar95", "cvar95_21d", "ulcer", "worst_21d", "time_under_water", "calmar")
LOWER_IS_BETTER = {"cvar95": True, "cvar95_21d": True, "ulcer": True, "worst_21d": False,
                   "time_under_water": True, "calmar": False}


def _returns(values):
    return [values[i + 1] / values[i] - 1 for i in range(len(values) - 1)]


def cvar(returns, level=CVAR_LEVEL):
    """Mean of the worst (1 - level) share of `returns`, as a positive loss (a gain gives a negative number)."""
    if not returns:
        raise MetricsError("cvar needs at least one return")
    s = sorted(returns)
    k = max(1, math.ceil((1 - level) * len(s) - 1e-9))
    return -sum(s[:k]) / k


def window_returns(values, n=SPIKE_WINDOW):
    return [values[i + n] / values[i] - 1 for i in range(len(values) - n)]


def ulcer_index(values):
    peak, sq = values[0], 0.0
    for v in values:
        if v > peak:
            peak = v
        sq += ((peak - v) / peak) ** 2
    return math.sqrt(sq / len(values))


def time_under_water(values):
    peak, run, longest = values[0], 0, 0
    for v in values:
        if v >= peak:
            peak, run = v, 0
        else:
            run += 1
            longest = max(longest, run)
    return longest


def _basket(values, cagr):
    w = window_returns(values) if len(values) > SPIKE_WINDOW else []
    mdd = max_drawdown(values)
    return {"cvar95": cvar(_returns(values)),
            "cvar95_21d": cvar(w) if w else None,
            "ulcer": ulcer_index(values),
            "worst_21d": min(w) if w else None,
            "time_under_water": time_under_water(values),
            "calmar": (cagr / mdd) if (cagr is not None and mdd > 0) else None}


def loss_basket(curve):
    """The six loss figures of one equity curve (see above). Calmar uses CAGR over calendar days, as compute()."""
    pts = _pairs(curve)
    vals = [e for _, e in pts]
    days = (pts[-1][0] - pts[0][0]).days
    cagr = (vals[-1] / vals[0]) ** (365.25 / days) - 1 if days > 0 else None
    return _basket(vals, cagr)


def basket_intervals(curve, n=200, block=SPIKE_WINDOW, seed=0, level=0.90, periods_per_year=TRADING_DAYS):
    """Block-bootstrap interval of each basket figure: {figure: [low, high]}, a `level` two-sided interval.

    The curve's daily returns are redrawn in circular blocks of `block` consecutive days (start any day, wrapping to the first day,
    random.Random(seed)), joined and cut to the original length, and a curve is rebuilt from them. Calmar in a
    redrawn curve uses years = days / periods_per_year. A figure that is None on a redrawn curve is left out;
    with no value left its interval is None. Same inputs and seed give the same answer."""
    import random
    vals = [e for _, e in _pairs(curve)]
    rets = _returns(vals)
    if not isinstance(n, int) or n < 1 or not isinstance(block, int) or block < 1:
        raise MetricsError("n and block must be positive integers")
    rng, L = random.Random(seed), len(rets)
    b = min(block, L)
    draws = {k: [] for k in BASKET}
    for _ in range(n):
        out = []
        while len(out) < L:
            i = rng.randrange(L)                      # circular blocks: every day drawn equally often (D28)
            out.extend(rets[i:i + b] if i + b <= L else rets[i:] + rets[:i + b - L])    # b <= L: one wrap at most
        v = [vals[0]]
        for r in out[:L]:
            v.append(v[-1] * (1 + r))
        years = L / periods_per_year
        cagr = (v[-1] / v[0]) ** (1 / years) - 1 if years > 0 and v[-1] > 0 else None
        for k, x in _basket(v, cagr).items():
            if x is not None:
                draws[k].append(x)
    lo_q, hi_q = (1 - level) / 2, 1 - (1 - level) / 2

    def q(s, p):
        return s[min(len(s) - 1, max(0, math.ceil(p * len(s)) - 1))]
    return {k: ([q(sorted(d), lo_q), q(sorted(d), hi_q)] if d else None) for k, d in draws.items()}


def basket_report(strategy_curve, benchmark_curve, n=200, block=SPIKE_WINDOW, seed=0, periods_per_year=TRADING_DAYS,
                  benchmark_intervals=None):
    """Strategy and benchmark baskets over identical dates, with block-bootstrap intervals and the
    strategy/benchmark ratio of each loss figure. Reported, not gated (the grid gates CVaR95 alone).
    `benchmark_intervals`: the benchmark's intervals already worked out for these dates (a grid reuses them)."""
    s, b = _pairs(strategy_curve), _pairs(benchmark_curve)
    if [d for d, _ in s] != [d for d, _ in b]:
        raise MetricsError("curves must cover identical dates")
    sb, bb = loss_basket(s), loss_basket(b)
    ratio = {k: (sb[k] / bb[k] if sb[k] is not None and bb[k] not in (None, 0) else None)
             for k in ("cvar95", "cvar95_21d", "ulcer")}
    return {"strategy": sb, "benchmark": bb, "ratio_to_benchmark": ratio,
            "intervals": {"strategy": basket_intervals(s, n, block, seed, periods_per_year=periods_per_year),
                          "benchmark": benchmark_intervals or basket_intervals(b, n, block, seed,
                                                                               periods_per_year=periods_per_year)},
            "bootstrap": {"n": n, "block": block, "seed": seed, "level": 0.90},
            "note": "ADR-0035: CVaR95 is gated in the grid (<= 0.75 x the benchmark's); the rest are reported only"}


def basket_ranks(baskets):
    """Mean rank of each basket over the six figures (1 = best; ties share the lower rank; a None figure ranks
    last). `baskets` is a list of loss_basket dicts; returns a list of floats in the same order."""
    n = len(baskets)
    total = [0.0] * n
    for k in BASKET:
        key = (lambda x: x) if LOWER_IS_BETTER[k] else (lambda x: -x)
        vals = [(math.inf if bk[k] is None else key(bk[k])) for bk in baskets]
        for i, v in enumerate(vals):
            total[i] += 1 + sum(1 for w in vals if w < v)
    return [t / len(BASKET) for t in total]
