import math
from common import *
# NaN open
b, led = mk()
b.begin_session(bar("AAA", D1, 10.0)); b.mark_close(bar("AAA", D1, 10.0))
b.begin_session(bar("AAA", D2, float("nan"), c=10.0, h=10, l=10))
try:
    r = b.submit(Order("AAA","buy",10,est_price=10.0,signal_date=D1)); print("NaN open result", r)
except Exception as e: print("NaN open raised", type(e).__name__, e)
print("cash", b.cash(), "pos", b.positions(), "fills", b.n_fills)
# zero open
b, led = mk()
b.begin_session(bar("AAA", D2, 0.0, c=10.0, h=10, l=0))
r = b.submit(Order("AAA","buy",10,est_price=10.0,signal_date=D1)); print("zero open", r, "cash", b.cash())
