import sys, math, random
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0,'/home/user/fin-tech-experiment'); sys.path.insert(0,'/home/user/fin-tech-experiment/scripts')
from engine.strategies import BuyAndHold, VolTarget, Context
import daily_paper_run as d
from engine.data import SessionClock, build_bar, validate_bars, ClockGate
random.seed(3)
ds=[]; x=date(2026,6,1)
while len(ds)<120:
    if x.weekday()<5: ds.append(x)
    x+=timedelta(1)
px=100; rows=[]
for i,dt in enumerate(ds):
    sig = 0.004 if dt<date(2026,9,25) else 0.03   # vol jumps in the week of 9/28? (calm until Fri 9/25 then rough)
    px*=1+random.gauss(0,sig); rows.append((dt,px))
clock=SessionClock(ds[0],ds[-1])
bars=tuple(validate_bars([build_bar('QQQ',dt,p,p,p,p,1000,clock) for dt,p in rows]))
gate=ClockGate(bars); strat=VolTarget(BuyAndHold('QQQ'),0.15)
nxt={ds[i]:ds[i+1] for i in range(len(ds)-1)}
diff=0;fri=0;other=0
for b in bars[40:-1]:
    vis=gate.visible(b.known_at); n=nxt[b.date]
    sim=Context(b.known_at,False,n.isocalendar()[:2]!=b.date.isocalendar()[:2])
    now=datetime.combine(b.date,datetime.min.time(),tzinfo=timezone.utc).replace(hour=23,minute=43)
    pap=Context(now,d.month_end_flag(vis,now),d.week_end_flag(vis,now))
    a=strat.target_weights(vis,sim); c=strat.target_weights(vis,pap)
    if a!=c:
        diff+=1; print(b.date,b.date.strftime('%a'),'sim',a,'paper',c, 'sim flag',sim.is_week_end,'paper flag',pap.is_week_end)
        if b.date.weekday()!=4: other+=1
print('days differing',diff,'non-friday',other)
# Monday-evening paper target equals Friday sim target?
for i,b in enumerate(bars[:-1]):
    if b.date.weekday()==4 and i>40:
        v=gate.visible(b.known_at); s=strat.target_weights(v,Context(b.known_at,False,True))
        m=bars[i+1]; vm=gate.visible(m.known_at)
        now=datetime.combine(m.date,datetime.min.time(),tzinfo=timezone.utc).replace(hour=23,minute=43)
        p=strat.target_weights(vm,Context(now,False,d.week_end_flag(vm,now)))
        print(b.date,s,p, 'match' if s==p else 'NO')
