import tempfile
from pathlib import Path
from datetime import date, timedelta
from engine.broker import SimBroker, Order, scale_costs, load_costs
from engine.governor import load_limits
from engine.ledger import Ledger
from engine.data import SessionClock, build_bar
R="/home/user/fin-tech-experiment/config/"
limits=load_limits(R+"limits.yaml"); costs=load_costs(R+"costs.yaml")
d2=scale_costs(costs,2)
for k in costs:
    print(k, costs[k], "->", d2[k])
costs_c=dict(costs); costs_c["commission_usd"]=0.5   # also check commission
d3=scale_costs(costs_c,2); print("commission",d3["commission_usd"])
def fill(c,sym,ac):
    clk=SessionClock(use_calendar=False,asset_class=ac)
    with tempfile.TemporaryDirectory() as t:
        led=Ledger(Path(t)/"l.jsonl"); b=SimBroker(2000,limits,c,led)
        b0=build_bar(sym,date(2026,12,3),100,101,99,100,1e6,clk); b1=build_bar(sym,date(2026,12,4),100,101,99,100,1e6,clk)
        b.begin_session(b0); b.mark_close(b0); b.begin_session(b1)
        r=b.submit(Order(sym,"buy",5.0,est_price=100.0,asset_class=ac,signal_date=date(2026,12,3)))
        return r
for ac,sym in (("us_equity","SPY"),("crypto","BTC/USD")):
    a=fill(costs,sym,ac); b=fill(d2,sym,ac)
    print(ac,"base price/fee",a.price,a.fee,"| doubled",b.price,b.fee,
          "| price cost bps",round((a.price/100-1)*1e4,3),round((b.price/100-1)*1e4,3),"fee bps",round(a.fee/(a.qty*a.price)*1e4,3),round(b.fee/(b.qty*b.price)*1e4,3))
