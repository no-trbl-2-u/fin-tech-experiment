"""Seeded block-bootstrap robustness check of a strategy equity curve vs a benchmark.

Purpose: show on the dashboard how often the strategy would still have beaten the
benchmark (and cut its drawdown) if the same daily returns had arrived in a different
order. Idea borrowed from the Monte Carlo "time machine" in
github.com/Jakeschincariol/day-trader-skill (MIT); this is our own implementation.

This is a robustness VIEW for the dashboard, NOT a gate: nothing here decides pass/fail
of any charter criterion. It must be fed tuning-window curves only, never the held-out
window.

Method: daily returns of both curves; blocks of `block` consecutive days are drawn with
the same start index for strategy and benchmark (so they stay paired and keep their
correlation), concatenated and truncated to the original length. Standard library only,
`random.Random(seed)`, so the same inputs and seed give identical output.
The per-path "gate" is: strategy total return >= benchmark total return AND
strategy max drawdown <= dd_ratio_max * benchmark max drawdown (benchmark drawdown 0
means the gate is false).
"""
import math
import random

from engine.metrics import max_drawdown


def _percentile(sorted_vals, p):
    """Nearest-rank percentile (p in 0..100) of an already sorted, non-empty list."""
    k = max(1, math.ceil(p / 100 * len(sorted_vals)))
    return sorted_vals[k - 1]


def _summary(vals):
    s = sorted(vals)
    return {"p5": _percentile(s, 5), "p50": _percentile(s, 50), "p95": _percentile(s, 95)}


def _check(values, name):
    for v in values:
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
            raise ValueError(f"{name} values must be positive finite numbers")


def replay(strategy_values, benchmark_values, n=1000, block=21, seed=0, dd_ratio_max=0.75):
    strategy_values = list(strategy_values)
    benchmark_values = list(benchmark_values)
    if len(strategy_values) != len(benchmark_values):
        raise ValueError("strategy and benchmark must have equal length")
    if not isinstance(block, int) or block < 1:
        raise ValueError("block must be >= 1")
    if len(strategy_values) < block + 1:
        raise ValueError("need at least block + 1 values")
    if not isinstance(n, int) or not 1 <= n <= 20000:
        raise ValueError("n must be between 1 and 20000")
    _check(strategy_values, "strategy")
    _check(benchmark_values, "benchmark")

    sv, bv = strategy_values, benchmark_values
    sr = [sv[i + 1] / sv[i] - 1 for i in range(len(sv) - 1)]
    br = [bv[i + 1] / bv[i] - 1 for i in range(len(bv) - 1)]
    length = len(sr)
    rng = random.Random(seed)
    nblocks = -(-length // block)

    s_tot, b_tot, s_dd = [], [], []
    beat = ddok = gate = 0
    for _ in range(n):
        sc, bc = [1.0], [1.0]
        s_eq = b_eq = 1.0
        for _b in range(nblocks):
            start = rng.randrange(length)             # circular blocks: every day drawn equally often (D28)
            for k in range(block):
                j = (start + k) % length
                if len(sc) > length:
                    break
                s_eq *= 1 + sr[j]
                b_eq *= 1 + br[j]
                sc.append(s_eq)
                bc.append(b_eq)
        st, bt = sc[-1] - 1, bc[-1] - 1
        sd, bd = max_drawdown(sc), max_drawdown(bc)
        beats = st >= bt
        dd_good = bd > 0 and sd <= dd_ratio_max * bd
        beat += beats
        ddok += dd_good
        gate += beats and dd_good
        s_tot.append(st)
        b_tot.append(bt)
        s_dd.append(sd)

    gaps = [a - b for a, b in zip(s_tot, b_tot)]
    return {"n": n, "block": block, "seed": seed,
            "gate_pass_rate": gate / n, "beat_return_rate": beat / n, "dd_ok_rate": ddok / n,
            "strategy_return_pct": _summary(s_tot), "benchmark_return_pct": _summary(b_tot),
            "return_gap_p50": _percentile(sorted(gaps), 50),
            "strategy_dd_pct": _summary(s_dd)}
