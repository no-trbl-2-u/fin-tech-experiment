import sys
sys.path.insert(0,"tests"); sys.path.insert(0,"scripts"); sys.path.insert(0,".")
from datetime import date, datetime, timezone
from synth import weekdays
from engine.data import SessionClock, build_bar, ClockGate
from engine.strategies import TrendSMA, Context
import daily_paper_run as cli
UTC=timezone.utc
ds=weekdays(date(2026,5,1),175)
px=lambda d: {5:100,6:100,7:100,8:100,9:100,10:100,11:200,12:200}[d.month] if d<=date(2026,12,4) else 200
clock=SessionClock(ds[0],ds[-1])
bars=tuple(build_bar("SPY",d,px(d),px(d)+1,px(d)-1,px(d),1,clock) for d in ds)
g=ClockGate(bars)
s=TrendSMA("SPY",3)
for now in [datetime(2026,11,30,23,43,tzinfo=UTC),datetime(2026,12,1,23,43,tzinfo=UTC)]:
    v=g.visible(now)
    f=cli.month_end_flag(v,now)
    print(now.date(),"last bar",v[-1].date,"month_end flag",f,"target",s.target_weights(v,Context(now,f,False)),"| with flag=True:",s.target_weights(v,Context(now,True,False)))
