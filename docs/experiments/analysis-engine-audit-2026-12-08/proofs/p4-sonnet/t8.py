from h import *
RULES="symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"
class Boom(FakeTrading):
    def submit_order(self, order_data): raise RuntimeError("network")
d=mkenv(RULES)
now=datetime(2026,12,3,23,43,tzinfo=UTC)
t=Boom()
rc=go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=now,rules=True)
print("first rc",rc)
t2=FakeTrading()
rc=go(d,"--submit",trading=t2,data=FakeData(date(2026,12,3),"QQQ"),now=datetime(2026,12,3,23,59,tzinfo=UTC),rules=True)
print("retry same day rc",rc,"sent",t2.submitted)
# delayed run crossing midnight then the next regular run
d=mkenv(RULES); t=FakeTrading()
go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=datetime(2026,12,4,0,5,tzinfo=UTC),rules=True)
