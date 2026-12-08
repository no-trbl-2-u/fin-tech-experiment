import sys, tempfile, os, json
from datetime import date, datetime, timezone
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import mk
from scripts import forward_sim as fs
from engine.governor import load_limits
from engine.broker import load_costs
limits = load_limits("config/limits.yaml"); costs = load_costs("config/costs.yaml")
S0 = date(2025, 1, 1)
R = [({"symbol":"SPY","strategy":"buyhold"}, True)]

def mkdir(end, trunc=None):
    d = tempfile.mkdtemp()
    for s, b in (("SPY",100),("QQQ",300)):
        mk.write(d, s, mk.series(S0, end, mk.wave(b)))
    return d

# D1: only first forward day exists (run on 2026-12-03 itself)
d = mkdir(date(2026,12,3))
try:
    r = fs.simulate(R, d, limits, costs, now=datetime(2026,12,3,22,tzinfo=timezone.utc)); print("1 day ran", r["days"])
except Exception as e:
    print("ONE FORWARD DAY ->", type(e).__name__, e)

# D2: truncated last CSV row mid-number (half-written file)
d = mkdir(date(2026,12,10))
p = os.path.join(d, "SPY.csv"); t = open(p).read().rstrip("\n").split("\n"); last = t[-1].split(",")
print("last row:", t[-1])
# cut inside close field: date,open,high,low,close  (volume missing)
open(p,"w").write("\n".join(t[:-1] + [",".join(last[:5])[:-2]]))
try:
    r = fs.simulate(R, d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc)); print("truncated ran", r["last_date"])
except Exception as e:
    print("TRUNCATED (no volume) ->", type(e).__name__, e)
# cut inside volume: "1000" -> "1"  (still a valid row)
open(p,"w").write("\n".join(t[:-1] + [",".join(last[:5]) + ",1"]))
r = fs.simulate(R, d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc)); print("truncated volume ran OK, last", r["last_date"], "(volume digits lost, nothing detects)")
# cut inside the close digits but with trailing comma and volume cut
row = last[:]; row[4] = row[4][:3]; row[5] = ""
open(p,"w").write("\n".join(t[:-1] + [",".join(row)]))
try:
    r = fs.simulate(R, d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc)); print("empty volume ran", r["last_date"])
except Exception as e:
    print("close cut + empty volume ->", type(e).__name__, e)
# D3: close cut but volume present
row = last[:]; row[4] = row[4][:3]
open(p,"w").write("\n".join(t[:-1] + [",".join(row)]))
r = fs.simulate(R, d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc)); print("close cut %s -> ran, last %s, close in file %s" % (last[4], r["last_date"], row[4]))

# E: shadow
d = mkdir(date(2026,12,10))
r = fs.simulate(R, d, limits, costs, now=datetime(2026,12,20,tzinfo=timezone.utc))
print("shadow since", r["shadow"]["since"], "curve first", r["shadow"]["curve"][0], "n", len(r["shadow"]["curve"]))
