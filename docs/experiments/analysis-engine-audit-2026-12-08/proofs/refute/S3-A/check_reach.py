"""Hand-made stand-in for the 8 forward rules (SPY/QQQ hold, vol-target, trend = hold when in trend).
How small is the spread of Sharpes, and how far is DSR from PSR at registry-sized N?"""
import random
from engine import overfit as o
random.seed(11)
T = 60
for trial in range(3):
    spy = [random.gauss(0.0005, 0.009) for _ in range(T)]
    qqq = [0.9 * s * 1.4 + random.gauss(0.0002, 0.005) for s in spy]
    rules = [spy, qqq, [x * 0.8 for x in qqq], [x * 1.1 for x in spy], list(qqq), list(spy),
             [x * 0.8 - 1e-6 for x in qqq], [x for x in qqq]]
    srs = [o.sharpe(r) for r in rules]
    var = o.sd(srs) ** 2
    ch = qqq
    sk, ku = o.skew_kurt(ch)
    print("path %d: SR ann %.2f var %.2e (1/T %.2e) PSR0 %.4f DSR N=168 %.4f N=1000 %.4f | paper V=1/T N=168 %.4f" % (
        trial, o.sharpe(ch, 252), var, 1 / T, o.psr(o.sharpe(ch), 0, T, sk, ku),
        o.dsr_of(ch, rules, 168), o.dsr_of(ch, rules, 1000), o.dsr(o.sharpe(ch), 1 / T, 168, T, sk, ku)))
