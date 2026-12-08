from h import *
import shutil, glob
from engine.governor import load_limits
RULES="symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"
real=load_limits(R+"/config/limits.yaml")
A=mkenv(RULES,limits=real)
data=lambda dt: FakeData(dt,"QQQ")
go(A,trading=FakeTrading(equity=100000.0),data=data(date(2026,12,3)),now=datetime(2026,12,3,23,43,tzinfo=UTC),rules=True)
t=FakeTrading(equity=70000.0)
go(A,"--submit",trading=t,data=data(date(2026,12,4)),now=datetime(2026,12,4,23,43,tzinfo=UTC),rules=True)
print("A day2 (30% drawdown) sent:",t.submitted,"latches:",[os.path.basename(p) for p in glob.glob(A+"/p/*latch*")])
tA=FakeTrading(equity=99000.0)
go(A,"--submit",trading=tA,data=data(date(2026,12,7)),now=datetime(2026,12,7,23,43,tzinfo=UTC),rules=True)
print("A day3, equity recovered, latch kept in same dir -> sent:",tA.submitted)
# workflow behaviour: next run starts from a fresh runner holding only ledger.jsonl
B=mkenv(RULES,limits=real); os.makedirs(B+"/p")
shutil.copy(A+"/p/ledger.jsonl",B+"/p/ledger.jsonl")     # only file persist-ledger pushes
tB=FakeTrading(equity=99000.0)
go(B,"--submit",trading=tB,data=data(date(2026,12,7)),now=datetime(2026,12,7,23,43,tzinfo=UTC),rules=True)
print("B fresh runner, same ledger.jsonl -> sent:",tB.submitted)
