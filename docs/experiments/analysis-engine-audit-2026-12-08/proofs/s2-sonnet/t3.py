from common import *
# orders_today consumed by broker refusals; max 2
lim=dict(LIM); lim["max_orders_per_day"]=2
b, led = mk(lim=lim)
b.begin_session(bar("AAA", D2, 10.0))
for i in range(3):
    r=b.submit(Order("AAA","buy",1,est_price=10.0,signal_date=D2)); print("same-day signal", type(r).__name__, getattr(r,'reasons',''))
r=b.submit(Order("AAA","buy",1,est_price=10.0,signal_date=D1)); print("valid after 2 refusals:", type(r).__name__, getattr(r,'reasons',''))
# insufficient cash, whole shares
b, led = mk(cash=100, fractional=False)
b.begin_session(bar("AAA", D2, 10.0))
r=b.submit(Order("AAA","buy",10,est_price=10.0,signal_date=D1)); print(type(r).__name__, getattr(r,'reasons',''), b.cash())
