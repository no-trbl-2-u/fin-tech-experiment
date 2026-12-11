"""Overfitting tests on return series (plan/18, chunk 18.2): Deflated Sharpe, PBO by CSCV.

Moved from scripts/analyze_checkin.py with the same formulas, so check-in 2's numbers stand (PBO 0.76,
DSR 0.90 at N=143 and 0.96 at N=29). Pure functions on lists of returns: no file, no network.

Refs: Bailey & Lopez de Prado (2014), "The Deflated Sharpe Ratio", Journal of Portfolio Management
40(5); Bailey, Borwein, Lopez de Prado & Zhu (2015), "The Probability of Backtest Overfitting"
(CSCV). Standard library only.

Every Sharpe here is per period (no annualising, zero risk-free rate) unless a name says `_ann`.
"""
import itertools
import math
from statistics import NormalDist

ND = NormalDist()
EULER = 0.5772156649015329


def mean(x):
    return sum(x) / len(x)


def sd(x):
    m = mean(x)
    return math.sqrt(sum([(v - m) ** 2 for v in x]) / (len(x) - 1))


def sharpe(r, ann=1.0):
    """Mean/sd of returns (zero risk-free), times sqrt(ann)."""
    s = sd(r)
    return mean(r) / s * math.sqrt(ann) if s > 0 else 0.0


def skew_kurt(r):
    """Population skewness and (non-excess) kurtosis."""
    m, n = mean(r), len(r)
    m2 = sum((v - m) ** 2 for v in r) / n
    m3 = sum((v - m) ** 3 for v in r) / n
    m4 = sum((v - m) ** 4 for v in r) / n
    return m3 / m2 ** 1.5, m4 / m2 ** 2


def psr(sr, sr_star, T, skew, kurt):
    """Probabilistic Sharpe Ratio (per-period Sharpes). P(true SR > sr_star)."""
    den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    return ND.cdf((sr - sr_star) * math.sqrt(T - 1) / math.sqrt(den))


def expected_max_sharpe(var, n):
    """E[max SR] over n independent trials with Sharpe variance var (Bailey & LdP 2014)."""
    return math.sqrt(var) * ((1 - EULER) * ND.inv_cdf(1 - 1 / n) + EULER * ND.inv_cdf(1 - 1 / (n * math.e)))


def dsr(sr, var, n, T, skew, kurt):
    """Deflated Sharpe Ratio: PSR against the Sharpe the best of `n` trials would show by luck alone."""
    return psr(sr, expected_max_sharpe(var, n), T, skew, kurt)


def dsr_of(returns, trial_returns, n):
    """DSR of one return series, `n` trials, the variance of the trials' Sharpes from `trial_returns`
    (a list of series, `returns` among them or not). None when it cannot be computed: under 3
    returns, under 2 trials with a spread of Sharpes, n under 2, or a series with no spread."""
    if n is None or n < 2 or len(returns) < 3 or len(trial_returns) < 2:
        return None
    if sd(returns) <= 0:
        return None
    srs = [sharpe(r) for r in trial_returns if len(r) >= 2]
    if len(srs) < 2:
        return None
    var = sd(srs) ** 2
    sk, ku = skew_kurt(returns)
    den = 1 - sk * sharpe(returns) + (ku - 1) / 4 * sharpe(returns) ** 2
    if den <= 0:
        return None
    return dsr(sharpe(returns), var, n, len(returns), sk, ku)


def cscv(matrix, S=16):
    """The dict of `_cscv` alone. matrix: trials x days (returns). Returns dict with pbo, logits, n_combos.
    Leading remainder days are dropped so blocks are equal. Best-by-Sharpe in sample; OOS rank by
    Sharpe (ties share the average rank); omega = rank/(N+1); logit = ln(omega/(1-omega))."""
    return _cscv(matrix, S)[0]


def _cscv(matrix, S):
    """(cscv's dict, whether every rule tied out of sample in every split)."""
    n, T = len(matrix), len(matrix[0])
    L = T // S
    off = T - L * S
    stats = []                       # stats[trial][block] = (sum, sumsq)
    for row in matrix:
        r = row[off:]
        stats.append([(sum(r[b * L:(b + 1) * L]), sum(v * v for v in r[b * L:(b + 1) * L])) for b in range(S)])

    def sr(i, blocks):
        m = len(blocks) * L
        s1 = sum(stats[i][b][0] for b in blocks)
        s2 = sum(stats[i][b][1] for b in blocks)
        var = (s2 - s1 * s1 / m) / (m - 1)
        return (s1 / m) / math.sqrt(var) if var > 0 else 0.0

    logits = []
    alike = True                     # every rule tied out of sample in every split (25.15, A25)
    for ins in itertools.combinations(range(S), S // 2):
        oos = [b for b in range(S) if b not in ins]
        sin = [sr(i, ins) for i in range(n)]
        best = max(range(n), key=lambda i: sin[i])
        sout = [sr(i, oos) for i in range(n)]
        alike = alike and all(v == sout[0] for v in sout)
        lower = sum(1 for v in sout if v < sout[best])
        ties = sum(1 for v in sout if v == sout[best])
        rank = lower + (ties + 1) / 2
        w = rank / (n + 1)
        logits.append(math.log(w / (1 - w)))
    ls = sorted(logits)
    med = (ls[len(ls) // 2 - 1] + ls[len(ls) // 2]) / 2 if len(ls) % 2 == 0 else ls[len(ls) // 2]
    return ({"pbo": sum(1 for v in logits if v < 0) / len(logits),
             "pbo_le_median": sum(1 for v in logits if v <= 0) / len(logits),
             "median_logit": med, "n_combos": len(logits), "block_days": L, "days_used": L * S, "days_dropped": off},
            alike)


ALIKE_NOTE = "rules alike: not known"
MIN_BLOCK = 5                        # days per CSCV block at the least; fewer and a block's Sharpe is noise


def pbo_of(matrix):
    """PBO of a set of trials on the same days, with the most blocks (16, 8 or 4) that give at least
    MIN_BLOCK days each. None when there are under 2 trials or too few days for 4 blocks. When every rule
    ties out of sample in every split (identical rules), `pbo` and `pbo_le_median` are None and `note` says
    "rules alike: not known"; partial ties keep today's numbers."""
    if len(matrix) < 2 or not matrix[0] or any(len(r) != len(matrix[0]) for r in matrix):
        return None
    T = len(matrix[0])
    for S in (16, 8, 4):
        if T // S >= MIN_BLOCK:
            c, alike = _cscv(matrix, S)
            if alike:                # identical rules rank mid-field in every split: that is no PBO of 0.0 (A25)
                return {**c, "pbo": None, "pbo_le_median": None, "blocks": S, "note": ALIKE_NOTE}
            return {**c, "blocks": S}
    return None
