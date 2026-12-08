import sys; sys.path[:0]=['tests','.']
from datetime import date, timedelta
from engine.data import SessionClock, build_bar
from engine.strategies import *
import math
clock=SessionClock(use_calendar=False)
def mkd(sym, dates, closes):
    return [build_bar(sym,d,c,c,c,c,1,clock) for d,c in zip(dates,closes)]
# monthly bars: one bar per month at day 28 -> 14 months
ds=[date(2019+ (m//12), m%12+1, 28) for m in range(0,26)]
# DualMomentum across year boundary: months=12
cl_a=[100+i for i in range(26)]
bars=mkd('A',ds,cl_a)+mkd('OUT',ds,[50]*26)
dm=DualMomentum(['A'],'OUT',12)
ctx=Context(None,True)
vis=sorted(bars,key=lambda b:(b.date,b.symbol))
r=dm.returns(vis,ctx); print('dual ret',r,'expected',cl_a[25]/cl_a[13]-1)
# TrendSMA
t=TrendSMA('A',3)
print(t.target_weights(vis[:2*3],ctx), t.month_end_closes([b for b in vis if b.symbol=='A'][:5],ctx))
# TSMOM expect closes[-1]>closes[-1-months]
ts=TSMOM('A',12)
print(ts.target_weights([b for b in vis if b.symbol=='A'],ctx))
# VolTarget: alternating +1%/-1% daily
d0=date(2020,1,6); days=[]
d=d0
while len(days)<60:
    if d.weekday()<5: days.append(d)
    d+=timedelta(days=1)
cl=[100.0]
for i in range(1,60): cl.append(cl[-1]*(1.01 if i%2 else 0.99))
bb=mkd('A',days,cl)
vt=VolTarget(BuyAndHold('A'),0.15,21,0.25)
# end at a Friday: index of a Friday
fi=[i for i,x in enumerate(days) if x.weekday()==4][5]
vis=bb[:fi+1]
ctx=Context(None,False,True)
rets=[cl[i]/cl[i-1]-1 for i in range(fi-20,fi+1)]
m=sum(rets)/21; sd=math.sqrt(sum((r-m)**2 for r in rets)/20)*math.sqrt(252)
print('vol',sd,'scale',vt.scale(vis,ctx),'expected',math.floor(min(1,0.15/sd)/0.25)*0.25)
# mid-week: should use last completed week
vis2=bb[:fi+3]; ctx2=Context(None,False,False)
print('midweek scale',vt.scale(vis2,ctx2), 'equal week-end?', vt.scale(vis,ctx))
# future leak test: change last-week closes, scale shouldn't change midweek
bb2=list(bb); 
print(vt.scale(vis2,ctx2)==vt.scale(vis,ctx))
# weights_to_orders
o=weights_to_orders({'A':1.0},{},10000,{'A':100.0},None)
print(o)
o=weights_to_orders({'A':0.5},{'A':99.502487},10000,{'A':100.0},None); print(o)
o=weights_to_orders({'A':0.0,'B':1.0},{'A':5.0},1000,{'A':10.0,'B':20.0},None); print(o)
print(weights_to_orders({'A':1.0},{},0.5,{'A':100.0},None))
try: print(weights_to_orders({'A':float('nan')},{},100,{'A':1.0},None))
except Exception as e: print('err',e)
# whole shares liquidation with fractional held
print(weights_to_orders({'A':0.0},{'A':2.5},1000,{'A':10.0},None,fractional=False))
