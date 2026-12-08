from h import *
import json
from engine.governor import load_limits
RULES="symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"
# T3: stale pending order for 3 days -> nothing printed / no alert record
d=mkenv(RULES)
t=FakeTrading()
go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=datetime(2026,12,3,23,43,tzinfo=UTC),rules=True)
print("---- 3 days later, order still open")
go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=datetime(2026,12,6,23,43,tzinfo=UTC),rules=True)
kinds=[(r["kind"],r["payload"].get("msg")) for r in Ledger(d+"/p/ledger.jsonl")]
print(kinds)

# T4: real limits.yaml; account $100k, strategy loses the whole $2000 virtual stake
real=load_limits(R+"/config/limits.yaml")
d=mkenv(RULES, limits=real)
t=FakeTrading(equity=100000.0, positions=[NS(symbol="QQQ",qty="3.7")])
go(d,trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=datetime(2026,12,3,23,43,tzinfo=UTC),rules=True)   # peak note 100000
t.acct=NS(equity="98000",cash="98000",last_equity="100000")     # whole $2000 stake gone, in one day
open(d+"/dummy","w")
go(d,"--submit",trading=t,data=FakeData(date(2026,12,4),"QQQ"),now=datetime(2026,12,4,23,43,tzinfo=UTC),rules=True)
import glob
print("latches:",glob.glob(d+"/p/*latch*"))
for r in Ledger(d+"/p/ledger.jsonl"):
    if r["kind"]=="note": print(r["payload"].get("msg"), {k:v for k,v in r["payload"].items() if k in("equity","peak_equity","drawdown_pct")})
print("orders sent",t.submitted)
