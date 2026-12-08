from common import *
# clipped buy: cash 1000, open 100 -> price 100.1, fee 1; order 10 qty sized at close 99
b, led = mk()
b.begin_session(bar("AAA", D2, 100.0))
r=b.submit(Order("AAA","buy",10,est_price=99.0,signal_date=D1)); print(r, "cash", b.cash())
exp = int(((1000-1)/100.1)*1e6)/1e6; print("expected qty", exp, "cash exp", 1000-exp*100.1-1)
# sell all next day at 110: pnl
b.begin_session(bar("AAA", D3, 110.0)); b.mark_close(bar("AAA", D3, 110.0))
r=b.submit(Order("AAA","sell",r.qty,est_price=110.0,signal_date=D2)); print(r)
sp=110*(1-0.001); exp_pnl = r.qty*sp-1 - (r.qty*100.1+1)
print("exp pnl", exp_pnl, "got", r.realised_pnl, "cash", b.cash(), "tax", b.tax_report())
# crypto
b, led = mk(cash=10000)
b.begin_session(bar("BTC", D2, 100.0))
r=b.submit(Order("BTC","buy",10,est_price=100.0,asset_class="crypto",signal_date=D1)); print(r, "cash", b.cash(), "exp", 10000-10*100.1*(1+0.004))
# whole-share with fractional price/avg
b, led = mk(fractional=False)
b.begin_session(bar("AAA", D2, 10.0))
print(b.submit(Order("AAA","buy",2.5,est_price=10.0,signal_date=D1)))
# interest
b, led = mk(cash_rate={D1:0.0,D2:0.01,D3:0.01})
b.begin_session(bar("AAA", D1, 10.0))
b.begin_session(bar("AAA", D2, 10.0)); print("cash after D2", b.cash(), b.interest)
b.begin_session(bar("BBB", D2, 10.0)); print("same day 2nd symbol", b.cash())
b.begin_session(bar("AAA", D3, 10.0)); print("D3", b.cash(), b.interest)
