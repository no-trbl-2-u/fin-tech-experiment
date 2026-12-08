from h import *
RULES="symbol: QQQ\nstrategy: buyhold\nset_on: 2026-12-04\nset_by: claude\nreason: x\n"
# T1 symbol switch: account holds SPY, rules now say QQQ
d=mkenv(RULES)
now=datetime(2026,12,3,23,43,tzinfo=UTC)
t=FakeTrading(positions=[NS(symbol="SPY",qty="3.5")])
rc=go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=now,rules=True)
print("T1 rc",rc,"submitted",t.submitted)

# T2 pending order from a day with no fill (holiday gap) -> second buy next day
d=mkenv(RULES)
t=FakeTrading()
now1=datetime(2026,12,3,23,43,tzinfo=UTC)
rc1=go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=now1,rules=True)
now2=datetime(2026,12,4,23,43,tzinfo=UTC)   # next day; first order still 'accepted', no position yet
rc2=go(d,"--submit",trading=t,data=FakeData(date(2026,12,3),"QQQ"),now=now2,rules=True)
print("T2 rc",rc1,rc2,"orders sent",len(t.submitted),t.submitted)
