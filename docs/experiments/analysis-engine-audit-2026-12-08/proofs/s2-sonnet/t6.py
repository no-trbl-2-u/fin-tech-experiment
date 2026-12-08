from common import *
from engine.safety import Safety
p=tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
led=Ledger(os.path.join(p,"l.jsonl")); lim=dict(LIM); lim["max_position_pct"]=100
s=Safety(led,lim); b=SimBroker(1000.0,lim,COST,led,safety=s)
b.begin_session(bar("AAA", D1, 10.0)); b.mark_close(bar("AAA", D1, 10.0))
b.begin_session(bar("AAA", D2, 10.0))
print(b.submit(Order("AAA","buy",90,est_price=10.0,signal_date=D1)))   # ~$900
b.mark_close(bar("AAA", D2, 7.0))   # equity ~ 1000-900+630 = ~730 -> dd 27%
b.begin_session(bar("AAA", D3, 7.0))
print("buy:", b.submit(Order("AAA","buy",1,est_price=7.0,signal_date=D2)))
print("sell:", b.submit(Order("AAA","sell",10,est_price=7.0,signal_date=D2)))
print([os.path.basename(f) for f in os.listdir(p)])
# reducing sell of everything when halted but daily stop: allowed? also max_orders_per_day exempt?
lim2=dict(LIM); lim2["max_orders_per_day"]=1
b2,_=mk(lim=lim2); b2.begin_session(bar("AAA", D1, 10.0)); b2.begin_session(bar("AAA", D2, 10.0))
b2.submit(Order("AAA","buy",5,est_price=10.0,signal_date=D1))
print("exit after quota:", b2.submit(Order("AAA","sell",5,est_price=10.0,signal_date=D1)))
