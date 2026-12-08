import random, sys
from engine import overfit
N=120
def curve(mu,sig,seed):
    r=random.Random(seed); e=[2000.0]
    for _ in range(N-1): e.append(round(e[-1]*(1+r.gauss(mu,sig)),2))
    return e
def rets(e): return [e[i]/e[i-1]-1 for i in range(1,len(e))]
def near(e,seed,eps=0.0003):
    r=random.Random(seed); out=[e[0]]
    for i in range(1,len(e)): out.append(round(out[-1]*(e[i]/e[i-1]+r.gauss(0,eps)),2))
    return out
B=curve(0.0003,0.012,3); C=curve(0.0,0.011,4)
for mu in (0.002,0.003,0.004,0.005,0.006,0.007):
    A=curve(mu,0.01,22)
    small=overfit.dsr_of(rets(A),[rets(B),rets(A),rets(C)],200)
    big=overfit.dsr_of(rets(A),[rets(B),rets(A),rets(C)]+[rets(near(A,100+k)) for k in range(6)],200)
    print(f"mu={mu} ann sharpe={overfit.sharpe(rets(A),252):.2f} DSR 3 rules={small:.4f}  +6 near-copies={big:.4f}")
