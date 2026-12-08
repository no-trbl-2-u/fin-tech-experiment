from datetime import date, timedelta
from engine import regime
# 40 calm up days (+0.1%/day), then day 40 drops 6%.
vals=[100.0]
for i in range(1,45): vals.append(vals[-1]*1.001)
vals[41]=vals[40]*0.94            # crash on index 41
for i in range(42,45): vals[i]=vals[i-1]*1.001
d0=date(2026,12,3)
curve=[[d0+timedelta(days=i),v] for i,v in enumerate(vals)]
tg=regime.tags(curve)
print("tag day before crash (idx40):",tg[40][1])
print("tag ON crash day (idx41):",tg[41][1])
w=regime.worst_days(curve,curve,tg,n=1)
print("worst day:",w[0]["date"],w[0]["return"],"regime:",w[0]["regime"])
