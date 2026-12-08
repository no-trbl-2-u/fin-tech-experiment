"""S3-A: hand-made returns only. Does dsr_of ignore n when trial Sharpes have no spread?"""
import random, math
from engine import overfit as o

random.seed(7)
T = 80
base = [random.gauss(0.0008, 0.01) for _ in range(T)]
print("challenger per-period SR", round(o.sharpe(base), 4), "ann", round(o.sharpe(base, 252), 3))
sk, ku = o.skew_kurt(base)
print("PSR vs 0:", round(o.psr(o.sharpe(base), 0, T, sk, ku), 4))

# 1. exact copies: var == 0
copies = [list(base) for _ in range(5)]
for n in (2, 10, 1000, 10000):
    print("exact copies n=%d dsr=%s" % (n, o.dsr_of(base, copies, n)))
# 2. near-copies: tiny noise
for eps in (1e-6, 1e-5, 1e-4, 1e-3):
    near = [base] + [[x + random.gauss(0, eps) for x in base] for _ in range(4)]
    var = o.sd([o.sharpe(r) for r in near]) ** 2
    print("eps=%g var=%.3e  n=10: %.4f  n=1000: %.4f  n=10000: %.4f  SR0(n=1000)=%.5f" % (
        eps, var, o.dsr_of(base, near, 10), o.dsr_of(base, near, 1000), o.dsr_of(base, near, 10000),
        o.expected_max_sharpe(var, 1000)))
# 3. reference: independent trials at null (sd of SR ~ 1/sqrt(T))
indep = [base] + [[random.gauss(0, 0.01) for _ in range(T)] for _ in range(20)]
var = o.sd([o.sharpe(r) for r in indep]) ** 2
print("indep trials var=%.4f (1/T=%.4f) n=1000 dsr=%.4f n=10000 dsr=%.4f" % (
    var, 1 / T, o.dsr_of(base, indep, 1000), o.dsr_of(base, indep, 10000)))
# 4. paper's null V=1/T at N=1000
print("paper-null V=1/T: dsr n=1000 = %.4f" % o.dsr(o.sharpe(base), 1 / T, 1000, T, sk, ku))
# 5. docstring check
print("docstring says None for 'under 2 trials with a spread of Sharpes':", o.dsr_of(base, copies, 1000) is None)
