"""DSR of a challenger as its edge grows, 7 other forward rules fixed, N=200, T=60 returns (the evidence bar's minimum)."""
import random
from engine import overfit
T=60
others=[]
for s in range(7):
    r=random.Random(1000+s); others.append([r.gauss(0.0004,0.01) for _ in range(T)])
base=random.Random(5); z=[base.gauss(0,0.01) for _ in range(T)]
m0=sum(z)/T; z=[v-m0 for v in z]          # zero-mean noise, sd ~0.01
for mu in (0.002,0.004,0.006,0.008,0.012,0.02,0.04):
    A=[v+mu for v in z]
    d=overfit.dsr_of(A,others+[A],200)
    d_out=overfit.dsr_of(A,others,200)
    print(f"daily mean {mu:.3f} ann Sharpe {overfit.sharpe(A,252):6.2f}  DSR (challenger in the spread)={d:.4f}  (challenger left out)={d_out:.4f}")
