import random, math
from engine import overfit as o, montecarlo as mc, regime as rg
# 1 DSR hand check
print("EMS n=100 var=1:", o.expected_max_sharpe(1,100), "expected ~2.5316")
# PSR hand: sr=0.1,T=250,skew0,kurt3,star0 -> cdf(0.1*sqrt(249)/sqrt(1+0.5*.01))
print(o.psr(0.1,0,250,0,3), o.ND.cdf(0.1*math.sqrt(249)/math.sqrt(1.005)))
# 2 calibration: N pure noise trials, best by SR, DSR with n=N
rng=random.Random(1); N=50;T=500;fp=0;R=300;ps=[]
for _ in range(R):
    tr=[[rng.gauss(0,0.01) for _ in range(T)] for _ in range(N)]
    best=max(tr,key=o.sharpe)
    d=o.dsr_of(best,tr,N); ps.append(d)
    fp+= d>0.95
print("DSR>0.95 rate on noise best-of-50:",fp/R, "mean dsr",sum(ps)/R)
# fat-tail noise (t-ish)
fp=0
for _ in range(R):
    tr=[[rng.gauss(0,0.01)*(5 if rng.random()<0.02 else 1) for _ in range(T)] for _ in range(N)]
    best=max(tr,key=o.sharpe); fp+= o.dsr_of(best,tr,N)>0.95
print("fat tail rate",fp/R)
# 3 CSCV on noise
rng=random.Random(2); vals=[]
for _ in range(10):
    m=[[rng.gauss(0,0.01) for _ in range(320)] for _ in range(21)]
    vals.append(o.cscv(m,16)["pbo"])
print("PBO noise N=21 (expect ~0.5):",sum(vals)/len(vals))
# 4 MC edge bias
import collections
cnt=collections.Counter()
class R2(random.Random): pass
L=252;b=21
rng=random.Random(0)
for _ in range(200000):
    s=rng.randrange(L-b+1)
    for j in range(s,s+b): cnt[j]+=1
print("freq idx0",cnt[0],"idx20",cnt[20],"mid",cnt[126],"last",cnt[L-1])
# 5 regime lookahead: calm series then crash day
curve=[[i,100.0] for i in range(40)]
v=100
for i in range(40):
    v*=1.0005; curve[i][1]=v
curve.append([40,v*0.90])
t=rg.tags(curve); print("day before crash:",t[39],"crash day:",t[40])
