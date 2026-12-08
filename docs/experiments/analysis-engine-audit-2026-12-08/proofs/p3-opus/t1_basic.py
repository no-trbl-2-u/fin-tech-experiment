import sys, tempfile, math
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from harness import *
from engine.data import load_bars_csv
tmp = tempfile.mkdtemp(dir="/tmp/engine-audit-proofs/p3-opus")
days = weekdays(date(2025,1,2), date(2026,12,8))
write(tmp, "SPY", days, seed=1); write(tmp, "QQQ", days, seed=3, drift=0.0006)
cands = [({"symbol":"SPY","strategy":"buyhold"}, False),
         ({"symbol":"QQQ","strategy":"tsmom","months":24}, False),
         ({"symbol":"QQQ","strategy":"tsmom","months":22}, False),
         ({"symbol":"QQQ","strategy":"trend","months":24}, False),
         ({"symbol":"QQQ","strategy":"trend_weekly","weeks":104}, False),
         ({"symbol":"QQQ","strategy":"trend_weekly","weeks":90}, False)]
res = fs.simulate(cands, tmp, LIMITS, COSTS, now=now_after(date(2026,12,8)))
print("days", res["days"], res["forward_start"], res["last_date"])
# hand calc SPY hold: decide at close of 12-03, buy at 12-04 open
bars = {b.date: b for b in load_bars_csv(f"{tmp}/SPY.csv", "SPY")}
c3 = bars[date(2026,12,3)].close; o4 = bars[date(2026,12,4)].open; cl = bars[date(2026,12,8)].close
buf = 0.005 + (COSTS["half_spread_bps"]+COSTS["slippage_bps"])/1e4
qty = math.floor(2000/(c3*(1+buf))*1e6+1e-6)/1e6
px = o4*(1+(COSTS["half_spread_bps"]+COSTS["slippage_bps"])/1e4)
cash = 2000 - qty*px - COSTS["commission_usd"]
hand = (cash + qty*cl)/2000 - 1
for r in res["results"]:
    print(r["label"], "ret", round(r["total_return"],6), "fills", r["fills"], "bench", round(r["benchmark_return"],6), "beats", r["beats_return"])
print("hand SPY hold", round(hand,6))
print("bench curve", res["benchmark_curve"])
