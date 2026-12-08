import sys, tempfile, copy
from datetime import date, datetime, timezone
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import mk
from scripts import forward_sim as fs
from engine.governor import load_limits
from engine.broker import load_costs
limits = load_limits("config/limits.yaml"); costs = load_costs("config/costs.yaml")
NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)
S0, E = date(2025, 1, 1), date(2026, 12, 14)

# ---- A: hand-known buy and hold
d = tempfile.mkdtemp()
spy = {}
def f(i, dt):
    return spy.get(dt, (100.0, 100.0))
spy = {date(2026,12,3):(100.0,110.0), date(2026,12,4):(112.0,113.0), date(2026,12,7):(113.0,114.0),
       date(2026,12,8):(114.0,115.0), date(2026,12,9):(115.0,116.0), date(2026,12,10):(116.0,117.0)}
mk.write(d, "SPY", mk.series(S0, date(2026,12,10), f))
res = fs.simulate([({"symbol":"SPY","strategy":"buyhold"}, True)], d, limits, costs, now=NOW)
print("days", res["days"], "last", res["last_date"])
bc = res["benchmark_curve"]; print("bench curve", bc)
# hand: signal at close 12-03 (110): qty = 2000/(110*(1+0.005+0.00015)), fill at open 12-04 = 112*(1.00015)
q = 2000/(110*(1.00515)); px = 112*1.00015; cash = 2000 - q*px
exp_end = cash + q*117.0
print("hand end equity %.4f  sim %.4f" % (exp_end, bc[-1][1]), "return hand %.6f sim %.6f" % (exp_end/2000-1, res["results"][0]["total_return"]))
print("first-day close-to-close move of SPY: +10%%; first point equity=%s (day-1 move not in curve)" % bc[0][1])
r = res["results"][0]
print("rule vs bench equal:", r["total_return"] == r["benchmark_return"], r["beats_return"])

# ---- B: rerun prefix stability incl. weekly rule and month rule (last day flag)
d2 = tempfile.mkdtemp()
mk.write(d2, "SPY", mk.series(S0, E, mk.wave(100)))
mk.write(d2, "QQQ", mk.series(S0, E, mk.wave(300, 0.03)))
rules = [({"symbol":"QQQ","strategy":"trend_weekly","weeks":10}, False), ({"symbol":"QQQ","strategy":"trend","months":3, "vol_target":0.15}, False),
         ({"symbol":"QQQ","strategy":"tsmom","months":6}, False)]
full = fs.simulate(rules, d2, limits, costs, now=NOW)
bad = 0
for cut in range(len(full["results"][0]["curve"])-1, 1, -1):
    cutdate = date.fromisoformat(full["results"][0]["curve"][cut][0])
    now2 = datetime(cutdate.year, cutdate.month, cutdate.day, 22, 0, tzinfo=timezone.utc)
    part = fs.simulate(rules, d2, limits, costs, now=now2)
    for a, b in zip(full["results"], part["results"]):
        n = len(b["curve"])
        if a["curve"][:n] != b["curve"]:
            bad += 1; print("PREFIX DIFF", a["label"], cutdate)
print("prefix-stability mismatches:", bad)
