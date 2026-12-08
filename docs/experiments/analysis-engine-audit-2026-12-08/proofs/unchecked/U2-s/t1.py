import tempfile, os, yaml
from datetime import date, datetime, timezone, timedelta
from engine import options as opt
from engine.broker import SimBroker, Order
from engine.data import Bar
from engine.ledger import Ledger
print("BS call", round(opt.bs_price("C",100,100,1,0.05,0.2),4), "put", round(opt.bs_price("P",100,100,1,0.05,0.2),4), "(10.4506, 5.5735)")
c=opt.parse_occ("SPY   240119C00400500"); print(c)
c=opt.parse_occ("SPY240621P00012000"); print(c)
limits=yaml.safe_load(open("/home/user/fin-tech-experiment/config/limits.yaml"))
cfg=yaml.safe_load(open("/home/user/fin-tech-experiment/config/options.yaml"))
cfg.update(vol_window_days=5, vol_premium=0.0, fill_point="mid", half_spread=0.0)
costs=yaml.safe_load(open("/home/user/fin-tech-experiment/config/costs.yaml"))
def mk(cfgx=cfg):
    d=tempfile.mkdtemp(); L=Ledger(os.path.join(d,"l.jsonl"))
    return SimBroker(10000,limits,costs,L,options=cfgx)
def bar(sym,d,o,c):
    return Bar(sym,d,o,max(o,c),min(o,c),c,1e6,datetime(2024,1,1,tzinfo=timezone.utc))
def run(sym, final_close, spot_path=None):
    b=mk()
    d0=date(2024,1,2)
    px=[100,101,100,102,101,103,102,104]
    days=[]
    d=d0
    while len(days)<len(px):
        if d.weekday()<5: days.append(d)
        d+=timedelta(1)
    for i,(d,p) in enumerate(zip(days,px)):
        bb=bar("SPY",d,p,p); b.begin_session(bb)
        if i==6:
            print("order",b.submit(Order(sym,"buy",1,None,"us_option",signal_date=days[5])))
            print("cash after buy",b.cash(), "eq",b.equity())
        b.mark_close(bb)
    return b,days
b,days=run("SPY240112C00100000",0)
print(days[-1])
# continue days beyond expiry
d=days[-1]
for k,p in enumerate([110,111]):
    d+=timedelta(1)
    while d.weekday()>4: d+=timedelta(1)
    bb=bar("SPY",d,p,p); b.begin_session(bb); print(d,"pos",b.positions(),"cash",b.cash(),"eq",b.equity()); b.mark_close(bb)
