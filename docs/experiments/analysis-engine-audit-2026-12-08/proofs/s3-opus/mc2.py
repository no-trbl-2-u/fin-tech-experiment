import random
from engine.montecarlo import replay
L=252; rng=random.Random(0)
bench=[100.0]
for i in range(L): bench.append(bench[-1]*(1+rng.gauss(0.0004,0.01)))
btot=bench[-1]/bench[0]-1
def strat(at):
    s=[100.0]
    for i in range(L):
        r=bench[i+1]/bench[i]-1
        s.append(s[-1]*(1+r-0.0004)*(1.2 if i==at else 1.0))   # small daily drag, one +20% day
    return s
for at in (0,5,126,246,251):
    s=strat(at); res=replay(s,bench,n=4000,block=21,seed=1)
    print(f"+20% day at return {at:3d}: actual gap {(s[-1]/s[0]-1)-btot:+.3f}; beat_return_rate={res['beat_return_rate']:.3f}; gap_p50={res['return_gap_p50']:+.3f}")
