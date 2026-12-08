import math
from common import *
from engine.backtest import run, run_multi
from engine.strategies import *
from engine.metrics import compute, cvar, max_drawdown, ulcer_index, time_under_water, window_returns, after_tax_return, benchmark_curve
from engine.data import ClockGate, LookaheadError
ok = lambda name, cond: print(("OK  " if cond else "BAD ") + name)
# 1 fill timing + costs both sides
ds = wdays(date(2021,1,4), 5)
cl=[100,101,102,103,104.0]; op=[99.5,100.5,101.5,102.5,103.5]
class OnOff:
    def target_weights(self, bars, ctx):
        return {"SPY": 1.0 if len(bars) < 3 else 0.0}
br, led = broker(10_000, half_spread_bps=10, slippage_bps=5, commission_usd=1)
cur = run(OnOff(), bars("SPY", ds, cl, op), br, led, ds[0], ds[-1])
f = recs(led,'fill')
ok("buy fills day1 open+15bps", f[0]['date']==ds[1].isoformat() and abs(f[0]['price']-100.5*1.0015)<1e-9)
ok("sell fills day3 open-15bps", f[1]['date']==ds[3].isoformat() and abs(f[1]['price']-102.5*0.9985)<1e-9)
q=f[0]['qty']; exp_q=math.floor(10000/(100*(1+0.005+0.0015))*1e6)/1e6
ok("buy qty sized from signal close w/ buffer", abs(q-exp_q)<1e-9)
cash_end = 10000 - q*100.5*1.0015 - 1 + q*102.5*0.9985 - 1
ok("equity after round trip", abs(cur[-1].equity-cash_end)<1e-6)
ok("equity day2 marked at close", abs(cur[2].equity-(10000-q*100.5*1.0015-1+q*102))<1e-6)
# 2 TrendSMA hand computed (monthly)
mds=[]; mcl=[]
for m in range(12):
    y,mo=2020+m//12,m%12+1
    mds += [date(y,mo,15), date(y,mo,28)]; mcl += [100+m, 100+m]
mcl[-1]=50.0  # last month-end crashes
bs = bars("SPY", mds, mcl)
t = TrendSMA("SPY", 3)
ok("TrendSMA month-end below avg -> 0", t.target_weights(bs, Context(bs[-1].known_at, True))=={"SPY":0.0})
ok("TrendSMA mid-month uses previous month-end", t.target_weights(bs, Context(bs[-1].known_at, False))=={"SPY":1.0})
ok("TrendSMA insufficient -> 0", TrendSMA("SPY",13).target_weights(bs, Context(bs[-1].known_at, True))=={"SPY":0.0})
ok("TSMOM 11m: 50 < 100 -> 0", TSMOM("SPY",11).target_weights(bs, Context(bs[-1].known_at, True))=={"SPY":0.0})
ok("TSMOM 10m prev: 110 > 100 -> 1", TSMOM("SPY",10).target_weights(bs, Context(bs[-1].known_at, False))=={"SPY":1.0})
# 3 DualMomentum base month across year boundary
a = bars("A", mds, [100.0]*23+[130.0]); b = bars("B", mds, [100.0]*23+[120.0]); o = bars("O", mds, [100.0]*24)
vis = tuple(sorted(a+b+o, key=lambda x:(x.date,x.symbol)))
dm = DualMomentum(["A","B"], "O", 11)
ok("DualMomentum picks A (dec 2020 vs jan 2020)", dm.target_weights(vis, Context(a[-1].known_at, True))=={"A":1.0,"B":0.0,"O":0.0})
ok("DualMomentum returns", abs(dm.returns(vis, Context(a[-1].known_at, True))["A"]-0.3)<1e-12)
# 4 metrics
pts=[(date(2020,1,1),100.0),(date(2020,7,1),120.0),(date(2021,1,1),90.0),(date(2022,1,1),110.0)]
m=compute(pts)
ok("total", abs(m['total_return']-0.1)<1e-12)
ok("cagr", abs(m['cagr']-(1.1**(365.25/731)-1))<1e-12)
ok("mdd", abs(m['max_drawdown']-0.25)<1e-12)
r=[0.2,-0.25,110/90-1]; mu=sum(r)/3; sd=math.sqrt(sum((x-mu)**2 for x in r)/2)
ok("vol sample sd*sqrt252", abs(m['volatility']-sd*math.sqrt(252))<1e-12)
ok("cvar 20 rets k=1", cvar(list(range(-10,10)))==10)
ok("cvar 21 rets k=2", cvar(list(range(-10,11)))==9.5)
ok("ulcer", abs(ulcer_index([100,50,100])-math.sqrt(0.25/3))<1e-12)
ok("tuw", time_under_water([100,90,95,100,99])==2)
ok("after_tax", abs(after_tax_return(100,120,10,0.3)-0.17)<1e-12 and after_tax_return(100,90,-10,0.3)==-0.1)
# 5 gate
g=ClockGate(bs)
try: g.bar_on(mds[-1], bs[-2].known_at); ok("lookahead raises", False)
except LookaheadError: ok("lookahead raises", True)
ok("visible at known_at includes bar", g.visible(bs[3].known_at)[-1]==bs[3] and len(g.visible(bs[3].known_at))==4)
from datetime import datetime, timezone
cb = bars("BTC", [date(2021,3,1)], [1.0], clock=CCLOCK)
ok("crypto known next 00:00 UTC", cb[0].known_at==datetime(2021,3,2,tzinfo=timezone.utc))
ok("equity summer 20:00 UTC", bars("X",[date(2021,7,1)],[1.0])[0].known_at.hour==20 and bars("X",[date(2021,1,4)],[1.0])[0].known_at.hour==21)
# 6 month-end / week-end flags in run: record ctx
seen=[]
class Rec:
    def target_weights(self, bars, ctx):
        seen.append((bars[-1].date, ctx.is_month_end, ctx.is_week_end)); return {"SPY":0.0}
ds2 = wdays(date(2021,1,25), 10)
br, led = broker()
run(Rec(), bars("SPY", ds2, [100.0]*10), br, led, ds2[0], ds2[-1])
me=[d for d,m,w in seen if m]; we=[d for d,m,w in seen if w]
ok("month-end flag on Jan 29 only", me==[date(2021,1,29)])
ok("week-end flag on Fridays (not final bar)", we==[date(2021,1,29)])
ok("strategy sees bar D but not D+1", all(d==x for (d,_,_),x in zip(seen, ds2)))
# 7 VolTarget vol math, equity
ds3=wdays(date(2021,1,4),30); c3=[100*(1.01 if i%3==0 else 0.995)**i for i in range(30)]
b3=bars("SPY",ds3,c3)
vt=VolTarget(BuyAndHold("SPY"),0.05,21,0.01)
cl=[x.close for x in b3][-22:]; rr=[cl[i]/cl[i-1]-1 for i in range(1,22)]; mu=sum(rr)/21
v=math.sqrt(sum((x-mu)**2 for x in rr)/20*252)
ok("VolTarget at week end", abs(vt.scale(b3, Context(b3[-1].known_at, False, True)) - math.floor(min(1,0.05/v)/0.01+1e-9)*0.01)<1e-12)
# not at week end -> drop current week
wk=b3[-1].date.isocalendar()[:2]; keep=[x for x in b3 if x.date.isocalendar()[:2]!=wk]
ok("VolTarget mid-week == last completed week", vt.scale(b3, Context(b3[-1].known_at, False, False))==vt.scale(tuple(keep), Context(keep[-1].known_at, False, True)))
# 8 benchmark curve
bc=benchmark_curve(b3, [ds3[0], ds3[5]], 1000)
ok("benchmark", abs(bc[1][1]-1000*c3[5]/c3[0])<1e-9)
