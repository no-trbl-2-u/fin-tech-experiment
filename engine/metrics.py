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


def _pairs(curve):
    out = []
    for p in curve:
        d, e = (p.date, p.equity) if hasattr(p, "equity") else p
        if not isinstance(d, date) or not isinstance(e, (int, float)) or not math.isfinite(e) or e <= 0:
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
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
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
    if start_equity <= 0:
        raise MetricsError("start_equity must be positive")
    return (end_equity - tax_rate * max(0.0, realised_pnl)) / start_equity - 1
