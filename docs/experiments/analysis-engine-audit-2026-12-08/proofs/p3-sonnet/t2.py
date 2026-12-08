import sys, tempfile, traceback
from datetime import date, datetime, timezone
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import mk
from scripts import forward_sim as fs
from engine.governor import load_limits
from engine.broker import load_costs
limits = load_limits("config/limits.yaml"); costs = load_costs("config/costs.yaml")
NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)
S0, E = date(2025, 1, 1), date(2026, 12, 14)

def run(rules, skipQ=(), endQ=E, skipS=(), endS=E, now=NOW):
    d = tempfile.mkdtemp()
    mk.write(d, "SPY", mk.series(S0, endS, mk.wave(100), skip=skipS))
    mk.write(d, "QQQ", mk.series(S0, endQ, mk.wave(300, 0.03), skip=skipQ))
    return fs.simulate(rules, d, limits, costs, now=now)

R = [({"symbol":"SPY","strategy":"buyhold"}, True), ({"symbol":"QQQ","strategy":"buyhold"}, False)]
# C1: QQQ lacks a mid-forward day
for label, kw in [("QQQ missing 12-08", dict(skipQ=(date(2026,12,8),))),
                  ("QQQ ends one day early", dict(endQ=date(2026,12,11))),
                  ("SPY missing 12-08 (QQQ has it)", dict(skipS=(date(2026,12,8),))),
                  ("SPY ends early (QQQ has 12-14)", dict(endS=date(2026,12,11)))]:
    try:
        r = run(R, **kw)
        print(label, "-> ran; last", r["last_date"], [(x["label"], len(x["curve"]), round(x["total_return"],4)) for x in r["results"]])
    except Exception as e:
        print(label, "-> RAISED", type(e).__name__, e)

# C2: history too short for allowed months=24 / weeks=104 / tsmom 23
r = run([({"symbol":"QQQ","strategy":"trend","months":24}, False), ({"symbol":"QQQ","strategy":"tsmom","months":23}, False),
         ({"symbol":"QQQ","strategy":"trend_weekly","weeks":104}, False), ({"symbol":"QQQ","strategy":"trend","months":12}, False)])
for x in r["results"]:
    print(x["label"], "fills", x["fills"], "return", x["total_return"], "start..end", x["start_equity"], x["end_equity"])
print("last_date", r["last_date"], "days", r["days"])
