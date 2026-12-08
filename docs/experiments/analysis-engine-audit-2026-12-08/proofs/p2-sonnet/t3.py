from h import *
from engine import overfit
random.seed(3)
n=80
base=[random.gauss(0.003,0.01) for _ in range(n)]
a=base[:]
b=[x+random.gauss(0,0.0002) for x in base]   # near-identical rule
for N in (2,10,143,10000):
    print(N,"dsr_of two near-identical rules",round(overfit.dsr_of(a[1:],[a[1:],b[1:]],N),4),
          "sr",round(overfit.sharpe(a),4),"sr_b",round(overfit.sharpe(b),4))
# three rules, genuinely different
c=[random.gauss(0.0,0.01) for _ in range(n)]
for N in (2,143,10000):
    print(N,"3 diverse",round(overfit.dsr_of(a,[a,b,c],N),4))
print("var of sharpes near identical", overfit.sd([overfit.sharpe(a),overfit.sharpe(b)])**2)
