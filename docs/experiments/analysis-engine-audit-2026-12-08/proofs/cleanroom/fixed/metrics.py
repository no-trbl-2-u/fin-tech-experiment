"""Metrics from docs/specs/backtest-metrics.md and loop-log.md (Sharpe)."""
import math


def _rets(eq):
    return [eq[i + 1] / eq[i] - 1 for i in range(len(eq) - 1)]


def _sd(x):
    m = sum(x) / len(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1))


def compute(dates, eq, crypto=False):
    ann = 365 if crypto else 252
    tr = eq[-1] / eq[0] - 1
    days = (dates[-1] - dates[0]).days
    cagr = (eq[-1] / eq[0]) ** (365.25 / days) - 1 if days > 0 else None
    r = _rets(eq)
    vol = _sd(r) * math.sqrt(ann) if len(r) > 1 else None
    sd = _sd(r) if len(r) > 1 else 0
    sharpe = (sum(r) / len(r)) / sd * math.sqrt(252) if sd > 0 else None  # A20: sqrt(252) always
    peak, mdd = eq[0], 0.0
    for v in eq:
        peak = max(peak, v)
        mdd = max(mdd, 1 - v / peak)
    return dict(total_return=tr, cagr=cagr, volatility=vol, sharpe=sharpe, max_drawdown=mdd, **basket(dates, eq, cagr, mdd))


def cvar(r):
    if not r:
        return None
    k = max(1, math.ceil(0.05 * len(r)))
    worst = sorted(r)[:k]
    return -sum(worst) / k


def basket(dates, eq, cagr, mdd):
    r = _rets(eq)
    n = len(eq)
    r21 = [eq[i + 21] / eq[i] - 1 for i in range(n - 21)] if n > 21 else None
    peak, sq, run, best = eq[0], 0.0, 0, 0
    for v in eq:
        peak = max(peak, v)
        dd = 1 - v / peak
        sq += dd * dd
        if v < peak:
            run += 1
            best = max(best, run)
        else:
            run = 0
    return dict(
        cvar95=cvar(r),
        cvar95_21d=cvar(r21) if r21 else None,
        ulcer=math.sqrt(sq / n),
        worst_21d=min(r21) if r21 else None,
        time_under_water=best,
        calmar=(cagr / mdd) if mdd > 0 and cagr is not None else None,
    )


def benchmark_curve(closes, start_cash):
    return [start_cash * c / closes[0] for c in closes]
