import math, random
from statistics import NormalDist
from engine import overfit as o
ND=NormalDist()
# 1. formula spot values
print("PSR hand 0.9434:", round(o.psr(0.1,0.0,253,0.0,3.0),4))
print("E[max] n=100 var=1 hand 2.5314:", round(o.expected_max_sharpe(1.0,100),4))
# skew/kurt of known series: symmetric -> skew 0; two-point +-1 -> kurt 1
print("skew,kurt of [-1,1]*50 (0,1):", o.skew_kurt([-1,1]*50))
# 2. var==0 case: docstring says None when no spread of Sharpes
a=[0.01,-0.005,0.002,0.003,-0.001,0.004]
print("dsr_of with identical trials (doc says None):", o.dsr_of(a,[a,list(a)],10))
# 3. calibration: N noise trials, best by Sharpe, how often DSR>=0.95
rng=random.Random(1)
for N,T in ((10,250),(50,250),(10,60)):
    hits=0; R=600
    for _ in range(R):
        tr=[[rng.gauss(0,0.01) for _ in range(T)] for _ in range(N)]
        best=max(tr,key=o.sharpe)
        v=o.dsr_of(best,tr,N)
        hits+= v is not None and v>=0.95
    print(f"N={N} T={T}: FP rate of DSR>=0.95 on noise (target <=0.05):", hits/R)
# fat tails calibration (t3 returns)
hits=0;R=600;N=10;T=250
for _ in range(R):
    tr=[[rng.gauss(0,1)/math.sqrt(rng.gammavariate(1.5,1/1.5))*0.01 for _ in range(T)] for _ in range(N)]
    best=max(tr,key=o.sharpe); v=o.dsr_of(best,tr,N); hits+= v is not None and v>=0.95
print("fat-tailed t3 noise FP rate:",hits/R)
