import sys; sys.path[:0]=['tests','.']
exec(open('docs/experiments/analysis-engine-audit-2026-12-08/proofs/pilot-sonnet/t1.py').read().split('# A:')[0])
# spy strategy: record flags & visible last date
class Spy:
    def __init__(s): s.log=[]
    def target_weights(s,bars,ctx):
        s.log.append((bars[-1].date,ctx.is_month_end,ctx.is_week_end,ctx.now)); return {'SPY':1.0}
bars=mk('SPY',date(2020,1,27),[100]*12)
b,led=mkb(); sp=Spy()
run(sp,bars,b,led,bars[0].date,bars[-1].date)
for x in sp.log: print(x[0],x[0].strftime('%a'),x[1],x[2])
# start mid: sessions from index 3; visible includes earlier bars
b,led=mkb(); sp=Spy()
run(sp,bars,b,led,bars[3].date,bars[-1].date); print(sp.log[0][0], len(sp.log))
# sizing with crypto-less costs: flat prices, cash idle
bars=mk('SPY',date(2020,1,6),[100]*5)
b,led=mkb()
cur=run(BuyAndHold('SPY'),bars,b,led,bars[0].date,bars[-1].date)
print('cash idle',b.cash(), 'pos',b.positions())
# TrendSMA signal flip: sell fills next open, and cost on both sides
closes=[100,100,100,110,90,90,90]
bars=mk('SPY',date(2020,1,6),closes,opens=[100,100,100,105,95,92,91])
class S1:
    def target_weights(s,bars,ctx): return {'SPY':1.0 if bars[-1].close>=100 and bars[-1].close<=110 and len(bars)>=2 else 0.0}
b,led=mkb(half_spread_bps=10,slippage_bps=5,commission_usd=1)
cur=run(S1(),bars,b,led,bars[0].date,bars[-1].date)
print(b.positions(),round(b.cash(),2),[round(p.equity,2) for p in cur])
import json
for l in open(led._path if hasattr(led,'_path') else led.path): 
    r=json.loads(l); print(r.get('kind') or r.get('type'), str(r)[:230])
