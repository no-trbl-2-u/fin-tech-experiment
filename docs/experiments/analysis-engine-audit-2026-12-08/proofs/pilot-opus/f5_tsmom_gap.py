# TSMOM/TrendSMA count month-ends by position, not calendar: one missing month in the data makes a
# "12-month" lookback reach 13 calendar months back. Nothing in data.py detects a missing month/session.
from common import *
from engine.strategies import TSMOM, DualMomentum, Context
from engine.data import ClockGate
mds=[]; mcl=[]
for m in range(15):
    y,mo=2020+m//12,m%12+1
    if (y,mo)==(2020,6): continue          # June 2020 missing from the file
    mds.append(date(y,mo,28)); mcl.append(100.0)
mcl[0]=200.0   # Jan 2020 = 200, Feb..=100 ; latest month-end Mar 2021 = 120
mcl[1]=130.0   # Feb 2020 = 130
mcl[-1]=120.0
bs=bars("SPY",mds,mcl); ClockGate(bs)  # accepted, no error
ctx=Context(bs[-1].known_at, True)
print("TSMOM(12) at Mar 2021: compares to", "Mar 2020 expected (close 100) -> 120>100 -> 1.0")
print("actual:", TSMOM("SPY",12).target_weights(bs, ctx), " closes[-13] =", [b.close for b in bs][-13], "date", bs[-13].date)
