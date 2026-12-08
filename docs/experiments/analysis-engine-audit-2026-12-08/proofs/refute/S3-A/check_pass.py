"""Can a challenger pass DSR>=0.95 at N=1000 purely because its fellows are near-copies?"""
import random
from engine import overfit as o
random.seed(3)
T = 80
base = [random.gauss(0.0025, 0.01) for _ in range(T)]
sk, ku = o.skew_kurt(base)
print("SR per period %.4f ann %.2f PSR0 %.4f" % (o.sharpe(base), o.sharpe(base, 252), o.psr(o.sharpe(base), 0, T, sk, ku)))
near = [base] + [[x + random.gauss(0, 1e-4) for x in base] for _ in range(5)]
indep = [base] + [[random.gauss(0, 0.01) for _ in range(T)] for _ in range(5)]
for n in (10, 168, 1000, 10000):
    print("n=%5d near-copies dsr=%.4f | independent fellows dsr=%.4f | paper null V=1/T dsr=%.4f" % (
        n, o.dsr_of(base, near, n), o.dsr_of(base, indep, n), o.dsr(o.sharpe(base), 1 / T, n, T, sk, ku)))
