import random
from engine import overfit as o
rng=random.Random(3)
x=[0.004+rng.gauss(0,0.01) for _ in range(60)]
print("sharpe", round(o.sharpe(x),3))
print("identical trials, N=1000 ->", o.dsr_of(x,[x,list(x),list(x)],1000), "(docstring: None)")
y=[v*1.0001 for v in x]; z=[v+1e-7 for v in x]
print("near-identical trials, N=1000 ->", o.dsr_of(x,[x,y,z],1000))
print("E[max] at N=1000 with var=1/T (noise spread):", o.expected_max_sharpe(1/60,1000))
print("DSR with var=1/T, N=1000:", o.dsr(o.sharpe(x),1/60,1000,60,*o.skew_kurt(x)))
