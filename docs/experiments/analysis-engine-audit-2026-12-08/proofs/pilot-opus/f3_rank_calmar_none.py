# basket_ranks: a curve with zero drawdown gets calmar None and is ranked LAST on calmar,
# below a curve that lost money with a deep drawdown.
from common import *
from engine.metrics import loss_basket, basket_ranks
ds = [date(2020,1,1)+timedelta(days=i) for i in range(30)]
up = [(d, 100*1.001**i) for i,d in enumerate(ds)]                     # never falls
bad = [(d, 100*(1 - 0.01*i) if i<15 else 85+0.1*(i-15)) for i,d in enumerate(ds)]  # -15% then partial recovery
A, B = loss_basket(up), loss_basket(bad)
print("calmar up:", A["calmar"], " calmar bad:", B["calmar"])
# per-figure rank for calmar only:
from engine.metrics import BASKET, LOWER_IS_BETTER
import math
vals=[math.inf if x["calmar"] is None else -x["calmar"] for x in (A,B)]
print("calmar ranks (1=best):", [1+sum(1 for w in vals if w<v) for v in vals])
print("mean ranks:", basket_ranks([A,B]))
