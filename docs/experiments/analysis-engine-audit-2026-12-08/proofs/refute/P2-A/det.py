"""Deterministic: real engine.overfit.dsr_of on hand-made series with exact Sharpes.
Challenger daily Sharpe s, K-1 others with the same shape and daily Sharpe c (perfectly alike)."""
import math, numpy as np
from engine import overfit
from statistics import NormalDist
rng = np.random.default_rng(1)
def series(T, sr, z):
    return list(0.01 * (z * 1.0) + 0.01 * sr)  # mean/sd = sr since z standardised
def stdz(T, seed):
    z = np.random.default_rng(seed).standard_normal(T); z = (z - z.mean()) / z.std(ddof=1); return z
for N in (21, 168):
    zN = overfit.expected_max_sharpe(1.0, N)
    print(f"N={N}: E[max] of unit-var = {zN:.3f}; K must exceed {zN**2:.1f} for DSR to rise with the edge (c=0)")
for T in (60, 126, 252):
    for K in (3, 8, 9, 14):
        for N in (21, 168):
            row = []
            for A in (1, 3, 6, 12, 30, 61):
                s = A / math.sqrt(252)
                zc = stdz(T, 7)
                ch = series(T, s, zc)
                others = [series(T, 0.7/math.sqrt(252), stdz(T, 7+0)) for _ in range(K - 1)]  # alike, ann 0.7
                inc = overfit.dsr_of(ch, [ch] + others, N)
                exc = overfit.dsr_of(ch, others + [series(T, 0.7/math.sqrt(252)+1e-4, stdz(T,7))], N)
                row.append(f"A={A}:{inc:.3f}/{exc:.3f}")
            print(f"T={T} K={K} N={N} incl/excl: " + "  ".join(row))
