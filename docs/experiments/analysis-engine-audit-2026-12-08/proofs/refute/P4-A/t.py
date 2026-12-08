import sys; sys.path.insert(0,"/home/user/fin-tech-experiment")
import datetime as dt
from engine.strategies import weights_to_orders
px=[500,505,498,510,520,515,515.1]
held=0.0; cash_slice=None
print("paper (min(equity,2000)) day by day")
n=0
for i,p in enumerate(px):
    value=held*p
    # real account equity ~100000 so min -> 2000
    acct_eq=100000+ (value-2000 if held else 0)
    eq=min(acct_eq,2000.0)
    o=weights_to_orders({"SPY":1.0},{"SPY":held} if held else {},eq,{"SPY":p},dt.date(2026,12,3+i))
    desc=[(x.side,round(x.qty,6),round(x.qty*p,2)) for x in o]
    print(i,p,"held",round(held,4),"value",round(value,2),desc)
    n+=len(o)
    for x in o: held+= x.qty if x.side=="buy" else -x.qty
print("orders",n,"of",len(px))
# compounding sim: shares fixed after day0
sh=2000/(500*1.005); print("sim shares",round(sh,4),"final value",round(sh*px[-1],2),"paper value",round(held*px[-1],2))
# the findings example: holding worth 2189
p=500; h=2189/p
o=weights_to_orders({"SPY":1.0},{"SPY":h},2000.0,{"SPY":p},dt.date(2026,12,10))
print([(x.side,x.qty,x.qty*p) for x in o])
