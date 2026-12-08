from datetime import date, timedelta
from h import *
from engine.backtest import run
from engine.strategies import *
from engine.data import SessionClock, build_bar
from engine.governor import load_limits
import yaml
costs=yaml.safe_load(open(REPO+"/config/costs.yaml"))
cc=SessionClock(asset_class="crypto")
ds=[date(2024,1,1)+timedelta(days=i) for i in range(4)]
op=[100,100,101.2,101.2]; cl=[100,100,101.2,101.2]   # +1.2% gap at open of day 2
bars=[build_bar("BTC/USD",d,o,o,o,c,1,cc) for d,o,c in zip(ds,op,cl)]
class T:
    def target_weights(s,b,c): return {"BTC/USD":1.0} if len(b)>=2 else {"BTC/USD":0.0}
br,L=broker(10000,costs)
c=run(T(),tuple(bars),br,L,ds[0],ds[-1]+timedelta(days=1),asset_class="crypto")
print(br.positions(), br.cash(), [ (r["kind"], r["payload"].get("reasons")) for r in L if r["kind"] in("refusal",)])
print("decisions",[r["payload"]["targets"] for r in L if r["kind"]=="decision"])
# crypto fee check: gap 0
bars=[build_bar("BTC/USD",d,100,100,100,100,1,cc) for d in ds]
br,L=broker(10000,costs); run(T(),tuple(bars),br,L,ds[0],ds[-1]+timedelta(days=1),asset_class="crypto")
f=[r["payload"] for r in L if r["kind"]=="fill"][0]; print(f["price"],"exp",100*(1+10/1e4),f["fee"],"exp",f["qty"]*f["price"]*25/1e4, "cash",br.cash(),"exp",10000-f["qty"]*f["price"]-f["fee"])
# cash rate
rates={d:0.0001 for d in bdays(date(2020,1,6),5)}
d=bdays(date(2020,1,6),5)
br,L=broker(1000,cash_rate=rates)
for x in mk("SPY",d,[100]*5): br.begin_session(x); br.mark_close(x)
print("interest",br.interest,"exp",1000*(1-(1.0001)**4)*-1)
