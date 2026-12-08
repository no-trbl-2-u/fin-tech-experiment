"""forward_sim crypto path on made-up bars: SPY/QQQ/IWM/IEF on weekdays, BTC/USD every calendar day."""
import os, sys, json, copy
from datetime import date, datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, "/home/user/fin-tech-experiment/scripts")
import forward_sim as fs
from engine.governor import load_limits
from engine.broker import load_costs
bars_dir = os.path.join(HERE, "bars"); os.makedirs(bars_dir, exist_ok=True)
start, end = date(2025, 1, 2), date(2026, 12, 8)
def write(name, days, price):
    with open(os.path.join(bars_dir, name + ".csv"), "w") as f:
        f.write("date,open,high,low,close,volume\n")
        for i, d in enumerate(days):
            p = price(i, d); f.write(f"{d},{p},{p*1.01},{p*0.99},{p},1000\n")
alld = [start + timedelta(n) for n in range((end - start).days + 1)]
wk = [d for d in alld if d.weekday() < 5]
for s, b in (("SPY", 500), ("QQQ", 400), ("IWM", 200), ("IEF", 100)):
    write(s, wk, lambda i, d, b=b: round(b * (1 + 0.0004 * i), 4))
def btc(i, d):
    p = 30000 * (1 + 0.003 * i)          # steady up-trend: btc-trend holds
    if d in (date(2026, 12, 5), date(2026, 12, 6)):   # Sat, Sun: -8%
        p *= 0.92
    return round(p, 2)
write("BTC_USD", alld, btc)
limits = load_limits("/home/user/fin-tech-experiment/config/limits.yaml")
costs = load_costs("/home/user/fin-tech-experiment/config/costs.yaml")
cands = [({"symbol": "SPY", "strategy": "buyhold"}, True)]
for now in (datetime(2026, 12, 8, 21, 23, tzinfo=timezone.utc), datetime(2026, 12, 9, 0, 30, tzinfo=timezone.utc)):
    res = fs.simulate(cands, bars_dir, limits, costs, now=now)
    bt = [b for b in res["baselines"] if b["id"] == "btc-trend"][0]
    print(now.isoformat(), "last_date", res["last_date"], "btc-trend:", bt["status"], bt.get("reason") or "",
          "| total_return", bt.get("total_return"), "max_dd", bt.get("max_drawdown"), "curve", bt.get("curve"))
    r = res["results"][0]
    print("   SPY hold base", r["total_return"], "stressed", r["stressed"]["total_return"], "bench2", r["stressed"]["benchmark_return"])
# the uncut daily curve, for comparison
from engine.data import load_bars_csv
from engine import baselines
from functools import partial
from engine.backtest import run
btcb = tuple(x for x in load_bars_csv(os.path.join(bars_dir, "BTC_USD.csv"), symbol="BTC/USD", asset_class="crypto") if x.known_at <= now)
curve, f, r = fs._run(baselines.build("btc-trend"), btcb, date(2026, 12, 8), limits, costs, partial(run, asset_class="crypto"))
eq = [p.equity for p in curve]; pk = eq[0]; dd = 0
for e in eq: pk = max(pk, e); dd = max(dd, 1 - e / pk)
print("uncut calendar-day curve:", [[p.date.isoformat(), round(p.equity, 2)] for p in curve], "max_dd", round(dd, 4))
