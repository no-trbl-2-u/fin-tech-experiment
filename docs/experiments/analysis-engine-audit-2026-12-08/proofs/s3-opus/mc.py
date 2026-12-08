import math, random
from engine.montecarlo import replay
L=252
rng=random.Random(0)
bench=[100.0]
for i in range(L): bench.append(bench[-1]*(1+rng.gauss(0.0004,0.01)))
btot=bench[-1]/bench[0]-1
def strat_with_jump(at):
    # strategy = benchmark path, plus one +20% day at return index `at`
    s=[100.0]
    for i in range(L):
        r=bench[i+1]/bench[i]-1
        s.append(s[-1]*(1+r)*(1.2 if i==at else 1.0))
    return s
for at in (0,10,126,241,251):
    s=strat_with_jump(at)
    res=replay(s,bench,n=4000,block=21,seed=1)
    print(f"jump at return {at:3d}: actual beats bench by {(s[-1]/s[0]-1)-btot:+.3f}; beat_return_rate={res['beat_return_rate']:.3f} return_gap_p50={res['return_gap_p50']:+.3f}")
# Expected: if the same daily returns arrive in a different order, the jump is always present -> beat rate 1.0
# Inclusion probability, analytic: per block start uniform on 0..L-b; nblocks=ceil(L/b)
b=21; nb=-(-L//b); K=L-b+1
for at in (0,126,251):
    p=min(at,b-1,L-1-at)+1 if True else 0
    starts=sum(1 for st in range(K) if st<=at<st+b)
    print(f"analytic P(return {at} appears at least once) = {1-(1-starts/K)**nb:.3f}")
