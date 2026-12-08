"""Shared synthetic harness (fake data and trading clients) for daily_paper_run proofs."""
import os, sys, tempfile, yaml
from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace as NS
R = "."   # the repo root: run from there, as run_all.sh does
sys.path.insert(0,R); sys.path.insert(0,R+"/tests"); sys.path.insert(0,R+"/scripts")
import daily_paper_run as cli
from helpers import relaxed_limits
from engine.ledger import Ledger
UTC=timezone.utc
ENV={"APCA_API_KEY_ID":"dummy-id","APCA_API_SECRET_KEY":"dummy-secret"}
def wd(start,end):
    d=start;o=[]
    while d<=end:
        if d.weekday()<5:o.append(d)
        d+=timedelta(days=1)
    return o
class FakeData:
    def __init__(self,last,price=500.0,n=300):
        ds=wd(last-timedelta(days=600),last)[-n:]
        self.bars=[NS(timestamp=datetime(d.year,d.month,d.day,5,tzinfo=UTC),open=price,high=price+1,low=price-1,close=price+i*0.1,volume=1000) for i,d in enumerate(ds)]
    def get_stock_bars(self,req): return NS(data={"SPY":self.bars})
class FakeTrading:
    def __init__(self,equity=10000.0,positions=None):
        self.acct=NS(equity=str(equity),cash=str(equity),last_equity=str(equity)); self.pos=positions or []; self.submitted=[]
    def get_account(self): return self.acct
    def get_all_positions(self): return self.pos
    def submit_order(self,order_data):
        self.submitted.append(order_data)
        return NS(id=f"id-{len(self.submitted)}",status=NS(value="accepted"),filled_qty="0",filled_avg_price=None)
def go(extra,trading,data,now,tmp):
    os.makedirs(tmp+"/exp",exist_ok=True)
    open(tmp+"/limits.yaml","w").write(yaml.safe_dump(relaxed_limits()))
    open(tmp+"/exp/0001-x.md","w").write("- status: shakedown\n")
    argv=["--experiment","0001","--limits",tmp+"/limits.yaml","--experiments-dir",tmp+"/exp","--ledger",tmp+"/p/ledger.jsonl","--stop-path",tmp+"/STOP",*extra]
    return cli.main(argv,data_client=data,trading_client=trading,request_builder=lambda *a:a,order_builder=lambda o:("REQ",o.symbol,o.side,o.qty),env=ENV,now=now)

