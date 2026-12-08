from h import *
from engine import overfit
random.seed(2)
r=[random.gauss(0.001,0.01) for _ in range(100)]
print("identical x2:",overfit.pbo_of([r,r[:]]))
print("independent x2 pure noise:", round(sum(overfit.pbo_of([[random.gauss(0,0.01) for _ in range(100)] for _ in range(2)])["pbo"] for _ in range(1))/1,3))
# random noise 6 trials averaged
vals=[overfit.pbo_of([[random.gauss(0,0.01) for _ in range(100)] for _ in range(6)])["pbo"] for _ in range(20)]
print("mean PBO pure noise 6 trials",round(sum(vals)/20,3))
# end-to-end via scorecard: two rules with identical curves
n=100
f=fwd(n,[(R1,True,r),(R2,False,r)],[0.0]*n)
o=ls.overfit_section(f,days(n),ls.load_forward(f)[2],{"n":50,"distinct":5,"effective":3,"cut":.7})
print("scorecard pbo identical rules",o["pbo"],o["pbo_blocks"],[ (x["label"],x["dsr_at_n"]) for x in o["rules"]])
