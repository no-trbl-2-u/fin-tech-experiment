# VolTarget annualises with sqrt(252) even for crypto bars (every calendar day).
import math, random
from common import *
from engine.strategies import VolTarget, BuyAndHold, Context
random.seed(1)
ds = [date(2021,1,4)+timedelta(days=i) for i in range(40)]   # every calendar day (crypto)
c=[100.0]
for i in range(39): c.append(c[-1]*(1+ (0.02 if i%2 else -0.02)))
bs = bars("BTC/USD", ds, c, clock=CCLOCK)
vt = VolTarget(BuyAndHold("BTC/USD"), target=0.30, lookback=21, step=0.01)
ctx = Context(bs[-1].known_at, False, True)
k = vt.scale(bs, ctx)
closes=[b.close for b in bs][-22:]
r=[closes[i]/closes[i-1]-1 for i in range(1,22)]
m=sum(r)/21; sd=math.sqrt(sum((x-m)**2 for x in r)/20)
print("daily sd", sd, "ann@252", sd*math.sqrt(252), "ann@365", sd*math.sqrt(365))
exp = math.floor(min(1,0.30/(sd*math.sqrt(365)))/0.01+1e-9)*0.01
print("expected weight (365):", exp, "actual:", k)
