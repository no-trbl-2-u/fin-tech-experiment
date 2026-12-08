import os, tempfile, math, random
from datetime import date, timedelta
from engine.data import build_bar, SessionClock
from engine.strategies import RegimeFilter
from engine import regime
from engine.backtest import run
from engine.broker import SimBroker, load_costs
from engine.governor import load_limits
from engine.ledger import Ledger
random.seed(1)
clock = SessionClock(use_calendar=False)
days = [date(2025, 1, 6) + timedelta(n) for n in range(120)]
days = [d for d in days if d.weekday() < 5]
closes = [100.0]
for _ in days[1:]:
    closes.append(closes[-1] * (1 + 0.0015 + random.gauss(0, 0.004)))   # up-calm
def mk(cl):
    return tuple(build_bar("QQQ", d, c, c * 1.01, c * 0.99, c, 1e6, clock) for d, c in zip(days, cl))
bars = mk(closes)
# 1) tag equals full-series tag at every day
rf = RegimeFilter("QQQ", ["up-calm"])
full = regime.tags([[b.date, b.close] for b in bars])
bad = [i for i in range(len(bars)) if rf.tag(bars[:i + 1]) != full[i][1]]
print("tag mismatches vs full series:", bad[:5], "first known index", next(i for i, t in enumerate(full) if t[1] != "unknown"))
# 2) hand check of one tag
i = 40; w = closes[i - 19:i + 1]; rets = [closes[j] / closes[j - 1] - 1 for j in range(i - 19, i + 1)]
m = sum(rets) / 20; sd = math.sqrt(sum((r - m) ** 2 for r in rets) / 19) * math.sqrt(252)
print("hand tag day 40:", ("up" if closes[i] >= sum(w) / 20 else "down") + "-" + ("volatile" if sd >= 0.2 else "calm"), "code:", full[i][1])
# 3) crash at day t's close: fills/equity through t unchanged; position closed at t+1 open
limits = load_limits("/home/user/fin-tech-experiment/config/limits.yaml"); costs = load_costs("/home/user/fin-tech-experiment/config/costs.yaml")
def go(bs):
    d = tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))
    led = Ledger(os.path.join(d, "l.jsonl")); br = SimBroker(2000.0, limits, costs, led)
    cv = run(RegimeFilter("QQQ", ["up-calm"]), bs, br, led, days[0], days[-1])
    fills = [(r["payload"]["side"], r["payload"].get("sim_date") or r["payload"].get("date"), r["payload"]["qty"]) for r in led if r["kind"] == "fill"]
    return cv, fills, br
t = 70
cv0, f0, _ = go(bars)
cl2 = closes[:t] + [c * 0.85 for c in closes[t:]]
cl2[t] = closes[t] * 0.85
cv1, f1, br1 = go(mk(cl2))
print("fills base:", f0[:3], "... n", len(f0))
print("fills crash:", f1, )
print("equity through t equal (except day t close mark):", [round(a.equity, 2) == round(b.equity, 2) for a, b in zip(cv0[:t], cv1[:t])].count(False), "diffs before t")
print("positions at end crash run:", br1.positions(), "tag at t:", regime.tags([[d, c] for d, c in zip(days, cl2)])[t][1])
