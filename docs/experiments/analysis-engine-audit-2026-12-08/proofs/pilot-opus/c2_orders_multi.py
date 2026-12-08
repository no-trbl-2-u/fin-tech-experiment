from common import *
from engine.strategies import weights_to_orders, Rotate, TrendSMADaily, Context
from engine.backtest import run_multi
ok = lambda n,c: print(("OK  " if c else "BAD ")+n)
o = weights_to_orders({"A":0.5}, {"A":100.0}, 10_000, {"A":100.0}, date(2021,1,1), buffer=0.0)
ok("1.0->0.5 sells 50", len(o)==1 and o[0].side=="sell" and abs(o[0].qty-50)<1e-9)
o = weights_to_orders({"A":0.0,"B":1.0}, {"A":3.3333333}, 1000, {"A":300.0,"B":10.0}, date(2021,1,1))
ok("liquidate exact held, sells first", o[0].side=="sell" and o[0].qty==3.3333333 and o[1].symbol=="B")
o = weights_to_orders({"A":1.0}, {}, 1000, {"A":0.5}, date(2021,1,1), buffer=0.0, fractional=False)
ok("whole shares floor", o[0].qty==2000)
o = weights_to_orders({"A":0.0004}, {}, 1000, {"A":10.0}, date(2021,1,1))
ok("under $1 skipped", o==[])
# TrendSMADaily
ds=wdays(date(2021,1,4),5); b=bars("X",ds,[1,2,3,4,1.0])
ok("daily sma 3: 1 < (3+4+1)/3 -> 0", TrendSMADaily("X",3).target_weights(b,None)=={"X":0.0})
ok("daily sma: 4 > 3 at bar 4", TrendSMADaily("X",3).target_weights(b[:4],None)=={"X":1.0})
# run_multi Rotate fractional switch with gap down: cut + fills land
ds=wdays(date(2021,1,4),8)
class Sw:
    def target_weights(self, bars, ctx):
        n=len({x.date for x in bars}); return {"A":1.0,"B":0.0} if n<3 else {"A":0.0,"B":1.0}
a=bars("A",ds,[100,100,100,90,90,90,90,90]); bb=bars("B",ds,[33.0]*8)
br,led=broker(10_000)
cur=run_multi(Sw(),{"A":a,"B":bb},br,led,ds[0],ds[-1])
f=recs(led,'fill')
ok("fractional switch: sell then buy B same day", [(x['symbol'],x['side'],x['date']) for x in f][1:]==[("A","sell",ds[3].isoformat()),("B","buy",ds[3].isoformat())])
ok("cash near zero after switch", 0 <= br.cash() < 0.05*cur[-1].equity)
