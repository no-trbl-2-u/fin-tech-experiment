from common import *
# dust sale blocked by min notional
b, led = mk()
b.begin_session(bar("AAA", D1, 10.0))
b.submit(Order("AAA","buy",1.0,est_price=10.0,signal_date=date(2024,1,1)))
print("held", b.positions())
b.begin_session(bar("AAA", D2, 0.5)); b.mark_close(bar("AAA", D2, 0.5))
r = b.submit(Order("AAA","sell",1.0,est_price=0.5,signal_date=D1)); print("sell full position worth $0.50:", r)
# stuck equal-ish: held 0.05 shares at $10
b, led = mk()
b.begin_session(bar("AAA", D2, 10.0))
r=b.submit(Order("AAA","buy",0.05,est_price=10.0,signal_date=D1)); print("buy 0.5 notional", r)
b, led = mk(); b.begin_session(bar("AAA", D2, 10.0))
r=b.submit(Order("AAA","buy",0.3,est_price=10.0,signal_date=D1)); print(r)
b.begin_session(bar("AAA", D3, 10.0))
r=b.submit(Order("AAA","sell",0.3,est_price=1.0,signal_date=D2)); print("sell via est_price 1.0 (0.3 notional):", r, b.positions())
