import os, sys, yaml, tempfile, shutil
from datetime import date, datetime, timezone, timedelta
from types import SimpleNamespace as NS
R="."
sys.path.insert(0,R+"/tests"); sys.path.insert(0,R+"/scripts"); sys.path.insert(0,R)
import daily_paper_run as cli
from helpers import relaxed_limits
from synth import weekdays
import engine.ledger as ledger_mod
from engine.ledger import Ledger
UTC=timezone.utc
ENV={"APCA_API_KEY_ID":"dummy-id","APCA_API_SECRET_KEY":"dummy-secret"}

class Clock:
    now=None
class FrozenDT(datetime):
    @classmethod
    def now(cls, tz=None): return Clock.now
ledger_mod.datetime=FrozenDT

class FakeData:
    def __init__(self, last, sym="SPY", price=500.0, days=300):
        ds=[d for d in weekdays(date(2025,8,1),500) if d<=last][-days:]
        self.sym=sym
        self.bars=[NS(timestamp=datetime(d.year,d.month,d.day,5,tzinfo=UTC),open=price,high=price+1,low=price-1,close=price+i*0.1,volume=1000) for i,d in enumerate(ds)]
    def get_stock_bars(self,req): return NS(data={self.sym:self.bars})

class FakeTrading:
    def __init__(self, equity=100000.0, positions=None, fill=False):
        self.acct=NS(equity=str(equity),cash=str(equity),last_equity=str(equity))
        self.pos=positions or []; self.submitted=[]; self.orders={}
    def get_account(self): return self.acct
    def get_all_positions(self): return self.pos
    def submit_order(self, order_data):
        self.submitted.append(order_data)
        o=NS(id=f"id-{len(self.submitted)}",status=NS(value="accepted"),filled_qty="0",filled_avg_price=None)
        self.orders[order_data[-1] if False else len(self.submitted)]=o
        return o
    def get_order_by_client_id(self, coid):
        return NS(id="id-1",status=NS(value="accepted"),filled_qty="0",filled_avg_price=None)

def mkenv(rules=None, limits=None):
    d=tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p4-sonnet")
    lim = limits if limits is not None else relaxed_limits()
    open(d+"/limits.yaml","w").write(yaml.safe_dump(lim))
    os.mkdir(d+"/exp"); open(d+"/exp/0001-x.md","w").write("- status: shakedown\n")
    if rules: open(d+"/rules.yaml","w").write(rules)
    return d

def go(d,*extra,trading,data,now,rules=False):
    Clock.now=now
    argv=["--experiment","0001","--limits",d+"/limits.yaml","--experiments-dir",d+"/exp","--ledger",d+"/p/ledger.jsonl","--stop-path",d+"/STOP",*extra]
    if rules: argv+=["--rules",d+"/rules.yaml"]
    return cli.main(argv,data_client=data,trading_client=trading,request_builder=lambda *a:a,order_builder=lambda o:("REQ",o.symbol,o.side,o.qty),env=ENV,now=now)
