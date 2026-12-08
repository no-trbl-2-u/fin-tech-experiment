"""Post-mortem regime tags are computed on the forward file's benchmark_curve (equity of a $2,000 SPY buy-and-hold,
rounded, flat on day one), not on SPY closes. Compare tags from prices vs from that equity curve."""
import os, sys, random, tempfile
from datetime import date, timedelta
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import forward_sim as fs
from engine import regime
from engine.data import build_bar, SessionClock
from engine.governor import load_limits
from engine.broker import load_costs
random.seed(10)
clock = SessionClock(use_calendar=False)
ds = [date(2026, 11, 2) + timedelta(n) for n in range(200)]; ds = [d for d in ds if d.weekday() < 5]
cl = [600.0]
for _ in ds[1:]:
    cl.append(cl[-1] * (1 + random.gauss(0, 0.0122)))      # ~19.4% annualised, near the 20% line
op = [c * (1 + random.gauss(0, 0.004)) for c in cl]           # opens differ from prior close
bars = tuple(build_bar("SPY", d, o, max(o, c) * 1.001, min(o, c) * 0.999, c, 1e6, clock) for d, o, c in zip(ds, op, cl))
limits = load_limits("/home/user/fin-tech-experiment/config/limits.yaml"); costs = load_costs("/home/user/fin-tech-experiment/config/costs.yaml")
bc, *_ = fs._curve({"symbol": "SPY", "strategy": "buyhold"}, bars, ds[-1], limits, costs)
eq = [[p.date.isoformat(), round(p.equity, 2)] for p in bc]
px = [[b.date.isoformat(), b.close] for b in bars if b.date >= fs.FORWARD_START]
te, tp = regime.tags(eq), regime.tags(px)
diff = [(a[0], a[1], b[1]) for a, b in zip(te, tp) if a[1] != b[1]]
print("forward days", len(eq), "tags differ on", len(diff), "of", sum(1 for t in tp if t[1] != 'unknown'), "known days; first:", diff[:4])
